from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from app.common.domain.community.canvas_limits import CANVAS_VIEW_WINDOW_DAYS


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasStatsResult:
    like_count: int
    comment_count: int
    view_count: int
    activity_score: int
    window_days: int = CANVAS_VIEW_WINDOW_DAYS
    window_started_on: date
    as_of: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasViewResult:
    recorded: bool
    stats: CanvasStatsResult


class CanvasStatsModule(Protocol):
    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasStatsResult: ...
    async def record(self, user_id: int, canvas_id: UUID) -> CanvasViewResult: ...
