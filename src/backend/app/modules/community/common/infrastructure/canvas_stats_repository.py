from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy import delete, func, select, tuple_

from app.modules.community.common.domain.canvas_stats import CanvasActivityCounts
from app.modules.community.common.infrastructure.canvas_repository import (
    CanvasTransaction,
    CanvasUnitOfWork,
)
from app.modules.community.common.infrastructure.schema import CanvasComment, CanvasLike, CanvasView
from app.modules.community.common.repository.canvas_stats import (
    CanvasStatsRepository as CanvasStatsRepositoryPort,
)


class CanvasStatsTransaction(CanvasTransaction):
    async def record_view(self, canvas_id: UUID, user_id: int, viewed_on: date) -> bool:
        if await self._db.get(CanvasView, (canvas_id, user_id, viewed_on)) is not None:
            return False
        self._db.add(CanvasView(canvas_id=canvas_id, user_id=user_id, viewed_on=viewed_on))
        await self._db.flush()
        return True

    async def activity_counts(
        self, canvas_id: UUID, *, at: datetime, start: date
    ) -> CanvasActivityCounts:
        since = datetime.combine(start, time.min, tzinfo=UTC)
        likes = (
            select(func.count()).select_from(CanvasLike).where(CanvasLike.canvas_id == canvas_id)
        )
        comments = (
            select(func.count())
            .select_from(CanvasComment)
            .where(CanvasComment.canvas_id == canvas_id, CanvasComment.status == "visible")
        )
        views = (
            select(func.count())
            .select_from(CanvasView)
            .where(
                CanvasView.canvas_id == canvas_id, CanvasView.viewed_on.between(start, at.date())
            )
        )
        recent_likes = likes.where(CanvasLike.created_at.between(since, at))
        recent_comments = comments.where(CanvasComment.created_at.between(since, at))
        row = (
            await self._db.execute(
                select(
                    likes.scalar_subquery(),
                    comments.scalar_subquery(),
                    views.scalar_subquery(),
                    recent_likes.scalar_subquery(),
                    recent_comments.scalar_subquery(),
                )
            )
        ).one()
        return CanvasActivityCounts(*row)

    async def prune_views(self, before: date, *, limit: int) -> int:
        columns = (CanvasView.canvas_id, CanvasView.user_id, CanvasView.viewed_on)
        rows = (
            await self._db.execute(
                select(*columns)
                .where(CanvasView.viewed_on < before)
                .order_by(CanvasView.viewed_on, CanvasView.canvas_id, CanvasView.user_id)
                .limit(limit)
            )
        ).all()
        if not rows:
            return 0
        result = await self._db.execute(
            delete(CanvasView)
            .where(tuple_(*columns).in_([tuple(row) for row in rows]))
            .execution_options(synchronize_session=False)
        )
        return result.rowcount


class CanvasStatsRepository(CanvasUnitOfWork[CanvasStatsTransaction], CanvasStatsRepositoryPort):
    transaction_type = CanvasStatsTransaction
