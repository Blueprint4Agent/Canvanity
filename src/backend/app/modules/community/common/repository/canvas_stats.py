from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from app.modules.community.common.domain.canvas_access import CanvasAccessReader
from app.modules.community.common.domain.canvas_stats import CanvasActivityCounts


class CanvasStatsTransaction(CanvasAccessReader, Protocol):
    async def record_view(self, canvas_id: UUID, user_id: int, viewed_on: date) -> bool: ...
    async def activity_counts(
        self, canvas_id: UUID, *, at: datetime, start: date
    ) -> CanvasActivityCounts: ...
    async def prune_views(self, before: date, *, limit: int) -> int: ...


class CanvasStatsRepository(Protocol):
    def transaction(
        self, *, write: bool = True
    ) -> AbstractAsyncContextManager[CanvasStatsTransaction]: ...
