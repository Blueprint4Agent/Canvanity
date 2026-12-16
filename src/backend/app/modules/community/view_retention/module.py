from datetime import UTC, datetime

from app.common.domain.community.canvas_limits import CANVAS_VIEW_CLEANUP_BATCH_SIZE
from app.modules.community.common.domain.window import view_window_start
from app.modules.community.common.repository.canvas_stats import CanvasStatsRepository

from .interface import ViewRetentionModule


class ViewRetentionModuleImpl(ViewRetentionModule):
    def __init__(self, repository: CanvasStatsRepository):
        self._repository = repository

    async def prune(self, *, at: datetime | None, limit: int) -> int:
        if type(limit) is not int or not 1 <= limit <= CANVAS_VIEW_CLEANUP_BATCH_SIZE:
            raise ValueError("Invalid view cleanup batch size.")
        async with self._repository.transaction() as tx:
            return await tx.prune_views(view_window_start(at or datetime.now(UTC)), limit=limit)
