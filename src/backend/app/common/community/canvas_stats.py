from dataclasses import dataclass
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.common.community.canvas_limits import CANVAS_VIEW_WINDOW_DAYS


@dataclass(frozen=True)
class CanvasActivityCounts:
    likes: int
    comments: int
    views: int
    recent_likes: int
    recent_comments: int


class CanvasStatsResponse(BaseModel):
    like_count: int = Field(ge=0)
    comment_count: int = Field(ge=0, description="현재 visible 댓글 수")
    view_count: int = Field(ge=0, description="최근30개 UTC 날짜의 계정별 일 조회 수 합계")
    activity_score: int = Field(
        ge=0, description="같은 기간 신규 좋아요+현재 visible 신규 댓글+view_count, 각1점"
    )
    window_days: int = CANVAS_VIEW_WINDOW_DAYS
    window_started_on: date
    as_of: datetime


class CanvasViewResponse(BaseModel):
    recorded: bool
    stats: CanvasStatsResponse
