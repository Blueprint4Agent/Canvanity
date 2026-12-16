"""Current access, UTC windows and explicit daily-view/activity policy."""

from uuid import UUID

from app.common.community.canvas import utc_now
from app.common.community.canvas_stats import CanvasStatsResponse, CanvasViewResponse
from app.common.community.window import view_window_start
from app.modules.community.canvas.interface import CanvasStatsModule
from app.modules.community.common.infrastructure.canvas_access import CanvasAccess
from app.modules.community.common.infrastructure.canvas_stats import CanvasStatsTransaction
from app.modules.community.common.repository import CanvasStatsRepository


class CanvasStatsModuleImpl(CanvasStatsModule):
    def __init__(self, access: CanvasAccess, repository: CanvasStatsRepository):
        self.access = access
        self.repository: CanvasStatsRepository[CanvasStatsTransaction] = repository

    @staticmethod
    async def _statistics(tx, canvas_id, at):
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
