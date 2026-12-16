from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

from sqlalchemy import (
    delete,
    func,
    select,
    text,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_policy import BoardMediaSlot
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.domain.board_audit import BoardMediaAuditChange
from app.modules.community.common.domain.board_media import (
    MAX_BOARD_MEDIA_ASSETS,
    MAX_BOARD_REVISION,
    MAX_PENDING_BOARD_MEDIA,
    now,
    utc,
)
from app.modules.community.common.exceptions import BoardException
from app.modules.community.common.infrastructure.schema import (
    Board,
    BoardMediaAsset,
    BoardMediaRef,
    BoardMemberAudit,
)
from app.modules.community.common.interface import BoardMediaSummary, BoardMediaUpdateResult
from app.modules.community.common.repository.board_media import (
    BoardMediaRepository as BoardMediaRepositoryPort,
)


def _summary(asset: BoardMediaAsset) -> BoardMediaSummary:
    return BoardMediaSummary(
        id=asset.id,
        content_type=asset.content_type,
        byte_size=asset.byte_size,
        width=asset.width,
        height=asset.height,
        frame_count=asset.frame_count,
        created_at=utc(asset.created_at),
        url=f"/api/v1/boards/{asset.board_id}/media/{asset.slot}/{asset.id}",
    )


class BoardMediaTransaction:
    def __init__(self, db: AsyncSession):
        from app.modules.community.common.infrastructure.board_repository import BoardTransaction

        self._db = db
        self.board = BoardTransaction(db)

    async def account_active(self, user_id: int) -> bool:
        from app.modules.community.common.infrastructure.users import users

        return (
            await self._db.scalar(
                select(users.c.id).where(users.c.id == user_id, users.c.is_active.is_(True))
            )
            is not None
        )

    async def current_batch(
        self, board_ids: list[UUID]
    ) -> dict[UUID, dict[str, BoardMediaSummary]]:
        rows = (
            await self._db.scalars(
                select(BoardMediaAsset)
                .join(
                    BoardMediaRef,
                    (BoardMediaRef.board_id == BoardMediaAsset.board_id)
                    & (BoardMediaRef.slot == BoardMediaAsset.slot)
                    & (BoardMediaRef.asset_id == BoardMediaAsset.id)
                    & (BoardMediaRef.asset_state == BoardMediaAsset.state),
                )
                .where(BoardMediaRef.board_id.in_(board_ids), BoardMediaAsset.state == "ready")
            )
        ).all()
        result = {key: {} for key in board_ids}
        for row in rows:
            result[row.board_id][row.slot] = _summary(row)
        return result

    async def current(
        self, board_id: UUID, slot: BoardMediaSlot, asset_id: UUID
    ) -> BoardMediaAsset | None:
        return await self._db.scalar(
            select(BoardMediaAsset)
            .join(
                BoardMediaRef,
                (BoardMediaRef.board_id == BoardMediaAsset.board_id)
                & (BoardMediaRef.slot == BoardMediaAsset.slot)
                & (BoardMediaRef.asset_id == BoardMediaAsset.id)
                & (BoardMediaRef.asset_state == BoardMediaAsset.state),
            )
            .where(
                BoardMediaAsset.id == asset_id,
                BoardMediaAsset.board_id == board_id,
                BoardMediaAsset.slot == slot,
                BoardMediaAsset.state == "ready",
            )
        )

    async def reserve(self, board: "Board", user_id: int, **values) -> BoardMediaAsset:
        from app.modules.community.common.domain.asset import PENDING_UPLOAD_SECONDS
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

        total = await self._db.scalar(
            select(func.count())
            .select_from(BoardMediaAsset)
            .where(BoardMediaAsset.board_id == board.id)
        )
        pending = await self._db.scalar(
            select(func.count())
            .select_from(BoardMediaAsset)
            .where(BoardMediaAsset.board_id == board.id, BoardMediaAsset.state == "pending")
        )
        if total >= MAX_BOARD_MEDIA_ASSETS or pending >= MAX_PENDING_BOARD_MEDIA:
            raise BoardException(BoardErrorCode.MEDIA_LIMIT_REACHED)
        asset = BoardMediaAsset(
            board_id=board.id,
            owner_id=user_id,
            upload_deadline=now() + timedelta(seconds=PENDING_UPLOAD_SECONDS),
            **values,
        )
        self._db.add(asset)
        await self._db.flush()
        await AssetTransaction(self._db).enqueue(
            asset, reason="upload_pending", available_at=asset.upload_deadline
        )
        return asset

    async def select(
        self,
        board: "Board",
        actor_id: int,
        slot: BoardMediaSlot,
        asset_id: UUID | None,
        reason: str,
    ) -> BoardMediaUpdateResult:
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

        reference = await self._db.get(BoardMediaRef, (board.id, slot))
        old_id = reference.asset_id if reference else None
        affected = {key for key in (old_id, asset_id) if key is not None}
        rows = (
            {
                row.id: row
                for row in (
                    await self._db.scalars(
                        select(BoardMediaAsset)
                        .where(
                            BoardMediaAsset.id.in_(affected),
                            BoardMediaAsset.board_id == board.id,
                            BoardMediaAsset.slot == slot,
                        )
                        .order_by(BoardMediaAsset.id)
                        .with_for_update()
                    )
                ).all()
            }
            if affected
            else {}
        )
        if asset_id is not None and (
            asset_id not in rows
            or rows[asset_id].state != "pending"
            or utc(rows[asset_id].upload_deadline) <= now()
        ):
            raise BoardException(BoardErrorCode.MEDIA_CONFLICT)
        if old_id is None and asset_id is None:
            return BoardMediaUpdateResult(
                board_id=board.id,
                slot=slot,
                media=None,
                board_revision=board.revision,
                changed=False,
            )
        if board.revision >= MAX_BOARD_REVISION:
            raise BoardException(BoardErrorCode.REVISION_EXHAUSTED)
        # Flush the ref removal before changing its RESTRICT FK target's state.
        if reference is not None:
            await self._db.delete(reference)
            await self._db.flush()
        cleanup = AssetTransaction(self._db)
        if old_id is not None:
            old = rows[old_id]
            old.state = "deleting"
            await self._db.flush()
            await cleanup.enqueue(
                old, reason="media_replaced" if asset_id else "media_removed", available_at=now()
            )
        summary = None
        if asset_id is not None:
            asset = rows[asset_id]
            asset.state = "ready"
            await self._db.flush()
            self._db.add(BoardMediaRef(board_id=board.id, slot=slot, asset_id=asset.id))
            await self._db.flush()
            await cleanup.protect(asset)
            summary = _summary(asset)
        before_revision = board.revision
        board.revision += 1
        board.updated_at = now()
        change = BoardMediaAuditChange(
            slot=slot,
            before_asset_id=old_id,
            after_asset_id=asset_id,
            before_revision=before_revision,
            after_revision=board.revision,
        )
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=actor_id,
                action="media_changed",
                changes={**change.model_dump(mode="json"), "reason": reason},
            )
        )
        await self._db.flush()
        return BoardMediaUpdateResult(
            board_id=board.id, slot=slot, media=summary, board_revision=board.revision, changed=True
        )

    async def upload_failed(self, asset_id: UUID) -> None:
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

        await AssetTransaction(self._db).upload_failed(asset_id, namespace="board-media")

    async def delete_board_media(self, board_id: UUID) -> None:
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

        assets = (
            await self._db.scalars(
                select(BoardMediaAsset)
                .where(BoardMediaAsset.board_id == board_id)
                .order_by(BoardMediaAsset.id)
                .with_for_update()
            )
        ).all()
        cleanup = AssetTransaction(self._db)
        for asset in assets:
            await cleanup.enqueue(
                asset,
                reason="board_deleted",
                available_at=max(now(), utc(asset.upload_deadline))
                if asset.state == "pending"
                else now(),
                preserve_upload_grace=True,
            )
        await self._db.execute(delete(BoardMediaRef).where(BoardMediaRef.board_id == board_id))
        await self._db.execute(delete(BoardMediaAsset).where(BoardMediaAsset.board_id == board_id))


class BoardMediaRepository(BoardMediaRepositoryPort):
    def __init__(self, db: OpenSession):
        self._open = db

    @asynccontextmanager
    async def transaction(self, *, write: bool = True) -> AsyncIterator[BoardMediaTransaction]:
        try:
            async with self._open() as db:
                if db.bind.dialect.name == "sqlite":
                    await db.execute(text("BEGIN IMMEDIATE" if write else "BEGIN"))
                elif not write:
                    await db.execute(
                        text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                    )
                yield BoardMediaTransaction(db)
                if write:
                    await db.commit()
        except SQLAlchemyError as error:
            raise BoardException(BoardErrorCode.UNAVAILABLE) from error

    async def upload_failed(self, asset_id: UUID) -> None:
        async with self.transaction() as tx:
            await tx.upload_failed(asset_id)
