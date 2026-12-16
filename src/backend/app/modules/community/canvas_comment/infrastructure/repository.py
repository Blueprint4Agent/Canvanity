from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    and_,
    or_,
    select,
)

from app.modules.community.canvas_comment.interface import CommentQuery
from app.modules.community.canvas_comment.repository import (
    CommentRepository as CommentRepositoryPort,
)
from app.modules.community.common.domain.canvas import utc_now
from app.modules.community.common.infrastructure.canvas_repository import (
    CanvasTransaction,
    CanvasUnitOfWork,
)
from app.modules.community.common.infrastructure.schema import CanvasComment


class CommentTransaction(CanvasTransaction):
    async def comment(self, canvas_id: UUID, comment_id: UUID) -> CanvasComment | None:
        return await self._db.scalar(
            select(CanvasComment).where(
                CanvasComment.id == comment_id, CanvasComment.canvas_id == canvas_id
            )
        )

    async def comments(
        self, canvas_id: UUID, query: CommentQuery, before: tuple[datetime, UUID] | None
    ) -> list[CanvasComment]:
        statement = select(CanvasComment).where(CanvasComment.canvas_id == canvas_id)
        if query.status == "visible":
            statement = statement.where(CanvasComment.status == "visible")
        if before:
            at, comment_id = before
            statement = statement.where(
                or_(
                    CanvasComment.created_at < at,
                    and_(CanvasComment.created_at == at, CanvasComment.id < comment_id),
                )
            )
        return list(
            (
                await self._db.scalars(
                    statement.order_by(
                        CanvasComment.created_at.desc(), CanvasComment.id.desc()
                    ).limit(query.limit + 1)
                )
            ).all()
        )

    async def add_comment(self, canvas_id: UUID, user_id: int, body: str) -> CanvasComment:
        row = CanvasComment(canvas_id=canvas_id, author_id=user_id, body=body)
        self._db.add(row)
        await self._db.flush()
        return row

    async def change_comment(
        self,
        row: CanvasComment,
        *,
        body: str | None = None,
        status: str | None = None,
        actor_id: int | None = None,
        reason: str | None = None,
    ) -> None:
        if body is not None:
            row.body = body
        if status is not None:
            row.status = status
            if status == "deleted":
                row.body = ""
            else:
                row.moderated_by, row.moderation_reason = actor_id, reason
        row.revision += 1
        row.updated_at = utc_now()
        await self._db.flush()


class CommentRepository(CanvasUnitOfWork[CommentTransaction], CommentRepositoryPort):
    transaction_type = CommentTransaction
