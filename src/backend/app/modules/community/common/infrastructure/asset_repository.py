from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import (
    and_,
    delete,
    func,
    or_,
    select,
    text,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.community_errors import AssetErrorCode
from app.common.domain.community.canvas_fields import as_utc
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.domain.asset import (
    CLEANUP_LEASE_SECONDS,
    CLEANUP_SETTLE_SECONDS,
    MAX_ASSETS_PER_CANVAS,
    MAX_CLEANUP_ATTEMPTS,
    PENDING_UPLOAD_SECONDS,
    UNUSED_ASSET_SECONDS,
    CleanupClaim,
)
from app.modules.community.common.domain.asset_keys import AssetNamespace, valid_asset_key
from app.modules.community.common.domain.canvas import utc_now
from app.modules.community.common.exceptions import AssetException
from app.modules.community.common.infrastructure.canvas_repository import CanvasTransaction
from app.modules.community.common.infrastructure.schema import (
    Asset,
    AssetDeletionOutbox,
    BoardMediaAsset,
    BoardMediaRef,
    Canvas,
    CanvasAssetRef,
)
from app.modules.community.common.infrastructure.users import users
from app.modules.community.common.repository.asset import AssetRepository as AssetRepositoryPort


class AssetTransaction:
    def __init__(self, db: AsyncSession):
        self._db = db
        self.context = CanvasTransaction(db)

    @staticmethod
    def cleanup_matches(asset: "Asset | BoardMediaAsset", job: AssetDeletionOutbox) -> bool:
        return (
            asset.board_id == job.board_id
            and asset.object_key == job.object_key
            and asset.storage_fingerprint == job.storage_fingerprint
            and asset.storage_location == job.storage_location
            and asset.state in {"pending", "ready", "deleting"}
        )

    async def asset(self, asset_id: UUID, *, locked: bool = False) -> Asset | None:
        query = select(Asset).where(Asset.id == asset_id)
        return await self._db.scalar(query.with_for_update() if locked else query)

    async def has_refs(self, asset_id: UUID) -> bool:
        return (
            await self._db.scalar(
                select(CanvasAssetRef.asset_id).where(CanvasAssetRef.asset_id == asset_id).limit(1)
            )
            is not None
        )

    async def publication_ref(self, canvas_id: UUID, asset_id: UUID) -> bool:
        return (
            await self._db.scalar(
                select(CanvasAssetRef.asset_id).where(
                    CanvasAssetRef.canvas_id == canvas_id,
                    CanvasAssetRef.asset_id == asset_id,
                    CanvasAssetRef.scope == "publication",
                )
            )
            is not None
        )

    async def _job(self, asset: "Asset | BoardMediaAsset") -> AssetDeletionOutbox | None:
        return await self._db.scalar(
            select(AssetDeletionOutbox)
            .where(
                AssetDeletionOutbox.storage_fingerprint == asset.storage_fingerprint,
                AssetDeletionOutbox.object_key == asset.object_key,
            )
            .with_for_update()
        )

    async def enqueue(
        self,
        asset: "Asset | BoardMediaAsset",
        *,
        reason: str,
        available_at: datetime,
        preserve_upload_grace: bool = False,
    ) -> None:
        job = await self._job(asset)
        if (
            preserve_upload_grace
            and job is not None
            and asset.state != "ready"
            and job.reason in {"upload_pending", "upload_failed"}
        ):
            available_at = max(
                as_utc(available_at), as_utc(asset.upload_deadline), as_utc(job.available_at)
            )
        if job is None:
            job = AssetDeletionOutbox(
                asset_id=asset.id,
                board_id=asset.board_id,
                object_key=asset.object_key,
                storage_fingerprint=asset.storage_fingerprint,
                storage_location=asset.storage_location,
                reason=reason,
                available_at=available_at,
            )
            self._db.add(job)
        else:
            job.reason, job.available_at, job.state = reason, available_at, "pending"
            job.attempts, job.lease_token, job.last_error = 0, None, None
        await self._db.flush()

    async def protect(self, asset: "Asset | BoardMediaAsset") -> None:
        job = await self._job(asset)
        if job is not None:
            job.state, job.lease_token, job.last_error = "protected", None, None
        await self._db.flush()

    async def reserve(
        self,
        canvas: Canvas,
        user_id: int,
        *,
        asset_id: UUID,
        object_key: str,
        fingerprint: str,
        location: dict,
        byte_size: int,
        width: int,
        height: int,
        frame_count: int,
        sha256: str,
    ) -> Asset:
        count = await self._db.scalar(
            select(func.count()).select_from(Asset).where(Asset.canvas_id == canvas.id)
        )
        if count >= MAX_ASSETS_PER_CANVAS:
            raise AssetException(AssetErrorCode.LIMIT_REACHED)
        asset = Asset(
            id=asset_id,
            board_id=canvas.board_id,
            canvas_id=canvas.id,
            owner_id=user_id,
            object_key=object_key,
            storage_fingerprint=fingerprint,
            storage_location=location,
            byte_size=byte_size,
            width=width,
            height=height,
            frame_count=frame_count,
            sha256=sha256,
            upload_deadline=utc_now() + timedelta(seconds=PENDING_UPLOAD_SECONDS),
        )
        self._db.add(asset)
        await self._db.flush()
        await self.enqueue(asset, reason="upload_pending", available_at=asset.upload_deadline)
        return asset

    async def ready(self, asset: Asset) -> None:
        if asset.state != "pending" or as_utc(asset.upload_deadline) <= utc_now():
            raise AssetException(AssetErrorCode.CONFLICT)
        asset.state = "ready"
        asset.expires_at = utc_now() + timedelta(seconds=UNUSED_ASSET_SECONDS)
        await self._db.flush()
        await self.enqueue(asset, reason="unused_upload", available_at=asset.expires_at)

    async def request_delete(self, asset: Asset) -> None:
        if await self.has_refs(asset.id):
            raise AssetException(AssetErrorCode.REFERENCED)
        asset.state = "deleting"
        await self._db.flush()
        await self.enqueue(asset, reason="explicit_delete", available_at=utc_now())

    async def delete_board_assets(self, board_id: UUID) -> None:
        assets = list(
            (
                await self._db.scalars(
                    select(Asset)
                    .where(Asset.board_id == board_id)
                    .order_by(Asset.id)
                    .with_for_update()
                )
            ).all()
        )
        for asset in assets:
            when = (
                max(utc_now(), as_utc(asset.upload_deadline))
                if asset.state == "pending"
                else utc_now()
            )
            await self.enqueue(
                asset, reason="board_deleted", available_at=when, preserve_upload_grace=True
            )
        await self._db.execute(delete(CanvasAssetRef).where(CanvasAssetRef.board_id == board_id))
        await self._db.execute(delete(Asset).where(Asset.board_id == board_id))

    async def replace_refs(
        self, canvas: Canvas, asset_ids: set[UUID], *, scope: Literal["draft", "publication"]
    ) -> None:
        # Caller holds Board/Canvas locks and validates the actual document. This is not a public API.
        existing = set(
            (
                await self._db.scalars(
                    select(CanvasAssetRef.asset_id).where(
                        CanvasAssetRef.canvas_id == canvas.id, CanvasAssetRef.scope == scope
                    )
                )
            ).all()
        )
        affected = existing | asset_ids
        rows = (
            {
                a.id: a
                for a in (
                    await self._db.scalars(
                        select(Asset)
                        .where(
                            Asset.id.in_(affected),
                            Asset.board_id == canvas.board_id,
                            Asset.canvas_id == canvas.id,
                        )
                        .order_by(Asset.id)
                        .with_for_update()
                    )
                ).all()
            }
            if affected
            else {}
        )
        if any(
            key not in rows
            or rows[key].state != "ready"
            or rows[key].canvas_id != canvas.id
            or rows[key].board_id != canvas.board_id
            for key in asset_ids
        ):
            raise AssetException(AssetErrorCode.INVALID_REFERENCE)
        await self._db.execute(
            delete(CanvasAssetRef).where(
                CanvasAssetRef.canvas_id == canvas.id, CanvasAssetRef.scope == scope
            )
        )
        self._db.add_all(
            [
                CanvasAssetRef(
                    board_id=canvas.board_id, canvas_id=canvas.id, asset_id=key, scope=scope
                )
                for key in asset_ids
            ]
        )
        await self._db.flush()
        for asset in rows.values():
            if await self.has_refs(asset.id):
                asset.expires_at = None
                job = await self._job(asset)
                if job:
                    job.state, job.lease_token, job.last_error = "protected", None, None
            else:
                asset.expires_at = utc_now() + timedelta(seconds=UNUSED_ASSET_SECONDS)
                await self.enqueue(asset, reason="unused_upload", available_at=asset.expires_at)
        await self._db.flush()

    async def upload_failed(
        self,
        asset_id: UUID,
        *,
        namespace: AssetNamespace = "canvas-assets",
    ) -> None:
        initial = (
            await self._db.execute(
                select(AssetDeletionOutbox.id).where(
                    AssetDeletionOutbox.asset_id == asset_id,
                    AssetDeletionOutbox.object_key.startswith(namespace + "/"),
                )
            )
        ).scalar_one_or_none()
        if initial is None:
            return
        asset, job = await self.job_context(initial)
        if job is None or (asset is not None and asset.state == "ready"):
            return  # Ambiguous commit: never compensate a confirmed ready upload.
        if asset is not None and not self.cleanup_matches(asset, job):
            job.state, job.last_error = "blocked", "asset_mismatch"
            return
        if asset is not None:
            asset.state = "deleting"
        job.state, job.reason = "pending", "upload_failed"
        job.available_at = max(
            utc_now() + timedelta(seconds=CLEANUP_SETTLE_SECONDS),
            as_utc(asset.upload_deadline) if asset is not None else as_utc(job.available_at),
        )
        job.attempts, job.lease_token, job.last_error = 0, None, None

    async def job_context(
        self, job_id: UUID
    ) -> tuple["Asset | BoardMediaAsset | None", AssetDeletionOutbox | None]:

        row = (
            await self._db.execute(
                select(
                    AssetDeletionOutbox.board_id,
                    AssetDeletionOutbox.asset_id,
                    AssetDeletionOutbox.object_key,
                ).where(AssetDeletionOutbox.id == job_id)
            )
        ).first()
        if row is None:
            return None, None
        await self.context.board.locked_board(row.board_id)
        model = BoardMediaAsset if row.object_key.startswith("board-media/") else Asset
        asset = await self._db.scalar(
            select(model).where(model.id == row.asset_id).with_for_update()
        )
        job = await self._db.scalar(
            select(AssetDeletionOutbox)
            .where(AssetDeletionOutbox.id == job_id)
            .with_for_update(skip_locked=True)
        )
        return asset, job

    async def key_live(self, job: AssetDeletionOutbox) -> bool:

        board_media = job.object_key.startswith("board-media/")
        other = await self._db.scalar(
            select(Asset.id)
            .where(
                Asset.storage_fingerprint == job.storage_fingerprint,
                Asset.object_key == job.object_key,
                True if board_media else Asset.id != job.asset_id,
            )
            .limit(1)
        )
        if other is not None or (not board_media and await self.has_refs(job.asset_id)):
            return True
        other_media = await self._db.scalar(
            select(BoardMediaAsset.id)
            .where(
                BoardMediaAsset.storage_fingerprint == job.storage_fingerprint,
                BoardMediaAsset.object_key == job.object_key,
                BoardMediaAsset.id != job.asset_id if board_media else True,
            )
            .limit(1)
        )
        current_media = await self._db.scalar(
            select(BoardMediaRef.asset_id)
            .join(BoardMediaAsset, BoardMediaAsset.id == BoardMediaRef.asset_id)
            .where(
                BoardMediaAsset.storage_fingerprint == job.storage_fingerprint,
                BoardMediaAsset.object_key == job.object_key,
            )
            .limit(1)
        )
        if other_media is not None or current_media is not None:
            return True
        # Profile references predate the asset registry and deliberately remain separate.
        return (
            await self._db.scalar(
                select(users.c.id)
                .where(
                    users.c.profile_photo["key"].as_string() == job.object_key,
                    users.c.profile_photo["storage"].as_string() == job.storage_fingerprint,
                )
                .limit(1)
            )
            is not None
        )


class AssetRepository(AssetRepositoryPort):
    def __init__(self, db: OpenSession):
        self._open = db

    @asynccontextmanager
    async def transaction(self, *, write: bool = True) -> AsyncIterator[AssetTransaction]:
        try:
            async with self._open() as db:
                if db.bind.dialect.name == "sqlite":
                    await db.execute(text("BEGIN IMMEDIATE" if write else "BEGIN"))
                yield AssetTransaction(db)
                if write:
                    await db.commit()
        except SQLAlchemyError as error:
            raise AssetException(AssetErrorCode.UNAVAILABLE) from error

    async def upload_failed(
        self,
        asset_id: UUID,
        *,
        namespace: AssetNamespace = "canvas-assets",
    ) -> None:
        async with self.transaction() as tx:
            await tx.upload_failed(asset_id, namespace=namespace)

    async def due(self, *, limit: int) -> list[UUID]:
        async with self.transaction(write=False) as tx:
            return list(
                (
                    await tx._db.scalars(
                        select(AssetDeletionOutbox.id)
                        .where(
                            AssetDeletionOutbox.state.in_(["pending", "processing"]),
                            AssetDeletionOutbox.available_at <= utc_now(),
                        )
                        .order_by(AssetDeletionOutbox.available_at, AssetDeletionOutbox.id)
                        .limit(limit)
                    )
                ).all()
            )

    async def claim(
        self, job_id: UUID, fingerprint: str, location: dict | None = None
    ) -> CleanupClaim | None:
        async with self.transaction() as tx:
            asset, job = await tx.job_context(job_id)
            if (
                job is None
                or job.state not in {"pending", "processing"}
                or as_utc(job.available_at) > utc_now()
            ):
                return None
            if job.storage_fingerprint != fingerprint or (
                location is not None and job.storage_location != location
            ):
                job.state, job.last_error = "blocked", "storage_mismatch"
                return None
            if not valid_asset_key(job.object_key, job.asset_id):
                job.state, job.last_error = "blocked", "invalid_key"
                return None
            if asset is not None and not tx.cleanup_matches(asset, job):
                job.state, job.last_error = "blocked", "asset_mismatch"
                return None
            if (
                asset is not None
                and asset.state == "pending"
                and as_utc(asset.upload_deadline) > utc_now()
            ):
                job.available_at = asset.upload_deadline
                return None
            if await tx.key_live(job):
                job.state, job.last_error = "protected", "live_reference"
                return None
            if job.attempts >= MAX_CLEANUP_ATTEMPTS:
                job.state, job.last_error, job.lease_token = "dead", "lease_expired", None
                return None
            if asset is not None:
                asset.state = "deleting"
                await tx._db.flush()
            job.state, job.lease_token = "processing", uuid4()
            job.attempts += 1
            job.available_at = utc_now() + timedelta(seconds=CLEANUP_LEASE_SECONDS)
            result = CleanupClaim(
                job.id, job.asset_id, job.lease_token, job.object_key, job.storage_fingerprint
            )
        return result

    async def finish(self, claim: CleanupClaim, *, error: str | None = None) -> bool:
        async with self.transaction() as tx:
            asset, job = await tx.job_context(claim.id)
            if job is None or job.state != "processing" or job.lease_token != claim.token:
                return False
            if (
                job.asset_id != claim.asset_id
                or job.object_key != claim.object_key
                or job.storage_fingerprint != claim.fingerprint
                or (
                    asset is not None
                    and (not tx.cleanup_matches(asset, job) or asset.state != "deleting")
                )
            ):
                job.state, job.last_error, job.lease_token = "blocked", "asset_mismatch", None
                return False
            if error is None:
                if asset is not None:
                    await tx._db.delete(asset)
                job.state, job.last_error = "done", None
            else:
                job.state = (
                    "blocked"
                    if error in {"invalid_key", "storage_mismatch"}
                    else "dead"
                    if job.attempts >= MAX_CLEANUP_ATTEMPTS
                    else "pending"
                )
                job.last_error = error
                job.available_at = utc_now() + timedelta(
                    seconds=min(3600, 60 * 2 ** min(job.attempts - 1, 6))
                )
            job.lease_token = None
        return True

    async def retry(self, job_id: UUID) -> bool:
        async with self.transaction() as tx:
            _, job = await tx.job_context(job_id)
            if job is None or (job.state == "processing" and as_utc(job.available_at) > utc_now()):
                return False
            job.state, job.attempts, job.lease_token, job.last_error = "pending", 0, None, None
            job.available_at = utc_now()
        return True

    async def inventory(self, *, limit: int = 50) -> list[dict]:
        async with self.transaction(write=False) as tx:
            jobs = (
                await tx._db.scalars(
                    select(AssetDeletionOutbox)
                    .where(
                        or_(
                            AssetDeletionOutbox.state.in_(["blocked", "dead", "processing"]),
                            and_(
                                AssetDeletionOutbox.state == "protected",
                                AssetDeletionOutbox.last_error.is_not(None),
                            ),
                        )
                    )
                    .order_by(AssetDeletionOutbox.available_at, AssetDeletionOutbox.id)
                    .limit(limit)
                )
            ).all()
            return [
                {
                    "id": str(j.id),
                    "state": j.state,
                    "attempts": j.attempts,
                    "last_error": j.last_error,
                    "fingerprint": j.storage_fingerprint,
                    "reason": j.reason,
                }
                for j in jobs
            ]
