"""Current access, UTC windows and explicit daily-view/activity policy."""

from datetime import datetime
from uuid import UUID

from app.common.domain.community.canvas import utc_now
from app.common.domain.community.canvas_stats import CanvasStatsResponse, CanvasViewResponse
from app.common.domain.community.window import view_window_start
from app.modules.community.common.domain.canvas_access import CanvasAccessPolicy
from app.modules.community.common.repository.canvas_stats import (
    CanvasStatsRepository,
    CanvasStatsTransaction,
)

from .interface import CanvasStatsModule


class CanvasStatsModuleImpl(CanvasStatsModule):
    def __init__(self, access: CanvasAccessPolicy, repository: CanvasStatsRepository):
        self.access = access
        self.repository = repository

    @staticmethod
    async def _statistics(
        tx: CanvasStatsTransaction, canvas_id: UUID, at: datetime
    ) -> CanvasStatsResponse:
        start = view_window_start(at)
        counts = await tx.activity_counts(canvas_id, at=at, start=start)
        return CanvasStatsResponse(
            like_count=counts.likes,
            comment_count=counts.comments,
            view_count=counts.views,
            activity_score=counts.recent_likes + counts.recent_comments + counts.views,
            window_started_on=start,
            as_of=at,
        )

    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasStatsResponse:
        async with self.repository.transaction(write=False) as tx:
            await self.access.read_context(
                tx, user_id, canvas_id, view="publication", metadata_only=True
            )
            return await self._statistics(tx, canvas_id, utc_now())

    async def record(self, user_id: int, canvas_id: UUID) -> CanvasViewResponse:
        async with self.repository.transaction() as tx:
            await self.access.read_context(
                tx, user_id, canvas_id, view="publication", write=True, metadata_only=True
            )
            at = utc_now()
            recorded = await tx.record_view(canvas_id, user_id, at.date())
            return CanvasViewResponse(
                recorded=recorded, stats=await self._statistics(tx, canvas_id, at)
            )
