from typing import Protocol
from uuid import UUID

from app.common.domain.community.canvas_stats import CanvasStatsResponse, CanvasViewResponse


class CanvasStatsModule(Protocol):
    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasStatsResponse: ...
    async def record(self, user_id: int, canvas_id: UUID) -> CanvasViewResponse: ...
