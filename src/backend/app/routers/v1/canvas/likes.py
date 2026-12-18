from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import ResponseModel
from app.usecases.canvas.get_canvas_like import GetCanvasLike, Input as GetCanvasLikeInput
from app.usecases.canvas.set_canvas_like import Input as SetCanvasLikeInput, SetCanvasLike

from .responses import READ_CODES, READ_ERRORS


class CanvasLikeResponse(ResponseModel):
    count: int = Field(ge=0)
    liked: bool


router = APIRouter(dependencies=[Depends(private_no_store)])


@router.get(
    "/canvases/{canvas_id}/like",
    response_model=CanvasLikeResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas_like(
    canvas_id: UUID,
    *,
    user: OptionalTokenUser,
    operation: GetCanvasLike,
) -> CanvasLikeResponse:
    output = await operation.execute(GetCanvasLikeInput(user.id if user else None, canvas_id))
    return CanvasLikeResponse.model_validate(output.value)


@router.put(
    "/canvases/{canvas_id}/like",
    response_model=CanvasLikeResponse,
    responses=error_responses(*READ_CODES, CanvasErrorCode.FORBIDDEN),
)
@inject
async def like_canvas(
    canvas_id: UUID,
    *,
    user: SessionUser,
    operation: SetCanvasLike,
) -> CanvasLikeResponse:
    output = await operation.execute(SetCanvasLikeInput(user.id, canvas_id, liked=True))
    return CanvasLikeResponse.model_validate(output.value)


@router.delete(
    "/canvases/{canvas_id}/like",
    response_model=CanvasLikeResponse,
    responses=error_responses(*READ_CODES, CanvasErrorCode.FORBIDDEN),
)
@inject
async def unlike_canvas(
    canvas_id: UUID,
    *,
    user: SessionUser,
    operation: SetCanvasLike,
) -> CanvasLikeResponse:
    output = await operation.execute(SetCanvasLikeInput(user.id, canvas_id, liked=False))
    return CanvasLikeResponse.model_validate(output.value)
