from dataclasses import dataclass
from datetime import date, datetime

from app.common.domain.community.canvas_limits import CANVAS_VIEW_WINDOW_DAYS


@dataclass(frozen=True, slots=True)
class CanvasActivityCounts:
    likes: int
    comments: int
    views: int
    recent_likes: int
    recent_comments: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasStatsResponse:
    like_count: int
    comment_count: int
    view_count: int
    activity_score: int
    window_days: int = CANVAS_VIEW_WINDOW_DAYS
    window_started_on: date
    as_of: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasViewResponse:
    recorded: bool
    stats: CanvasStatsResponse
