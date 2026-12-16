from uuid import UUID

from fastapi import APIRouter, Response, status

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.canvas import (
    CanvasMetadataValidationErrorResponse,
    CanvasPatchForm,
    CanvasResponse,
    CanvasRevisionForm,
)
from app.usecases.canvas.change_canvas import ChangeCanvas, Input as ChangeCanvasInput
from app.usecases.canvas.restore_canvas import Input as RestoreCanvasInput, RestoreCanvas
from app.usecases.canvas.trash_canvas import Input as TrashCanvasInput, TrashCanvas

from .responses import WRITE_CODES

router = APIRouter()


@router.patch(
    "/canvases/{canvas_id}",
    response_model=CanvasResponse,
    responses=error_responses(
        *WRITE_CODES,
        CanvasErrorCode.INVALID_SHELF,
        CanvasErrorCode.INVALID_STATE,
        CanvasErrorCode.INVALID_TAGS,
        extra={
            status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasMetadataValidationErrorResponse}
        },
    ),
)
@inject
async def change_canvas(
    canvas_id: UUID,
    form: CanvasPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeCanvas,
) -> CanvasResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ChangeCanvasInput(user.id, canvas_id, form.to_domain()))).value


@router.delete(
    "/canvases/{canvas_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(*WRITE_CODES, CanvasErrorCode.PUBLICATION_CONFLICT),
)
@inject
async def trash_canvas(
    canvas_id: UUID,
    form: CanvasRevisionForm,
    response: Response,
    *,
    user: SessionUser,
    operation: TrashCanvas,
) -> None:
    response.headers["X-Canvas-Revision"] = str(
        (await operation.execute(TrashCanvasInput(user.id, canvas_id, form.to_domain()))).value
    )
    response.headers["Cache-Control"] = "private, no-store"


@router.post(
    "/canvases/{canvas_id}/restore",
    response_model=CanvasResponse,
    responses=error_responses(*WRITE_CODES, CanvasErrorCode.RESTORE_EXPIRED),
)
@inject
async def restore_canvas(
    canvas_id: UUID,
    form: CanvasRevisionForm,
    response: Response,
    *,
    user: SessionUser,
    operation: RestoreCanvas,
) -> CanvasResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(RestoreCanvasInput(user.id, canvas_id, form.to_domain()))).value
