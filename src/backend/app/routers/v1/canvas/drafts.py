from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, status

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.canvas import (
    CanvasCreateForm,
    CanvasMetadataValidationErrorResponse,
    CanvasPublicationResponse,
    CanvasResponse,
)
from app.usecases.canvas.create_canvas import CreateCanvas, Input as CreateCanvasInput
from app.usecases.canvas.get_canvas import GetCanvas, Input as GetCanvasInput

from .responses import READ_CODES, READ_ERRORS

router = APIRouter()


@router.post(
    "/boards/{board_id}/canvases",
    response_model=CanvasResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        *READ_CODES,
        CanvasErrorCode.FORBIDDEN,
        CanvasErrorCode.INVALID_SHELF,
        CanvasErrorCode.INVALID_TAGS,
        extra={
            status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasMetadataValidationErrorResponse}
        },
    ),
)
@inject
async def create_canvas(
    board_id: UUID,
    form: CanvasCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateCanvas,
) -> CanvasResponse:
    result = (await operation.execute(CreateCanvasInput(user.id, board_id, form.to_domain()))).value
    response.headers["Location"] = f"/api/v1/canvases/{result.canvas.id}"
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.get(
    "/canvases/{canvas_id}",
    response_model=CanvasResponse | CanvasPublicationResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas(
    canvas_id: UUID,
    response: Response,
    view: Literal["draft", "publication"] | None = None,
    *,
    user: OptionalTokenUser,
    operation: GetCanvas,
) -> CanvasResponse | CanvasPublicationResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(GetCanvasInput(user.id if user else None, canvas_id, view=view))
    ).value
