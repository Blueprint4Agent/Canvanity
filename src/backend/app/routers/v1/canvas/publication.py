from uuid import UUID

from fastapi import APIRouter, Response, status

from app.common.community_errors import AssetErrorCode, CanvasErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.canvas import (
    CanvasDocumentValidationErrorResponse,
    CanvasPublicationMutationResponse,
    CanvasPublishForm,
    CanvasUnpublishForm,
)
from app.usecases.canvas.publish_canvas import Input as PublishCanvasInput, PublishCanvas
from app.usecases.canvas.unpublish_canvas import Input as UnpublishCanvasInput, UnpublishCanvas

from .responses import READ_CODES, WRITE_CODES

router = APIRouter()


@router.post(
    "/canvases/{canvas_id}/publish",
    response_model=CanvasPublicationMutationResponse,
    responses=error_responses(
        *WRITE_CODES,
        CanvasErrorCode.DOCUMENT_CONFLICT,
        CanvasErrorCode.PUBLICATION_CONFLICT,
        CanvasErrorCode.DOCUMENT_INVALID,
        CanvasErrorCode.INVALID_STATE,
        AssetErrorCode.INVALID_REFERENCE,
        extra={
            status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasDocumentValidationErrorResponse}
        },
    ),
)
@inject
async def publish_canvas(
    canvas_id: UUID,
    form: CanvasPublishForm,
    response: Response,
    *,
    user: SessionUser,
    operation: PublishCanvas,
) -> CanvasPublicationMutationResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(PublishCanvasInput(user.id, canvas_id, form.to_domain()))).value


@router.post(
    "/canvases/{canvas_id}/unpublish",
    response_model=CanvasPublicationMutationResponse,
    responses=error_responses(
        *READ_CODES,
        CanvasErrorCode.FORBIDDEN,
        CanvasErrorCode.PUBLICATION_CONFLICT,
        CanvasErrorCode.INVALID_STATE,
    ),
)
@inject
async def unpublish_canvas(
    canvas_id: UUID,
    form: CanvasUnpublishForm,
    response: Response,
    *,
    user: SessionUser,
    operation: UnpublishCanvas,
) -> CanvasPublicationMutationResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(UnpublishCanvasInput(user.id, canvas_id, form.to_domain()))
    ).value
