from uuid import UUID

from fastapi import APIRouter, Response

from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.injection import inject
from app.routers.common.canvas_stats import CanvasStatsResponse, CanvasViewResponse
from app.usecases.canvas.get_canvas_stats import GetCanvasStats, Input as GetCanvasStatsInput
from app.usecases.canvas.record_canvas_view import Input as RecordCanvasViewInput, RecordCanvasView

from .responses import READ_ERRORS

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
