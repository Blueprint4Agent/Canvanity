from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from app.common.domain.community.canvas_limits import CANVAS_VIEW_WINDOW_DAYS
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.injection import inject
from app.usecases.canvas.get_canvas_stats import GetCanvasStats, Input as GetCanvasStatsInput
from app.usecases.canvas.record_canvas_view import Input as RecordCanvasViewInput, RecordCanvasView

from .responses import READ_ERRORS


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


router = APIRouter()


@router.get(
    "/canvases/{canvas_id}/stats",
    response_model=CanvasStatsResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas_stats(
    canvas_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetCanvasStats,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(GetCanvasStatsInput(user.id if user else None, canvas_id))
    ).value


@router.put("/canvases/{canvas_id}/view", response_model=CanvasViewResponse, responses=READ_ERRORS)
@inject
async def record_canvas_view(
    canvas_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: RecordCanvasView,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(RecordCanvasViewInput(user.id, canvas_id))).value
