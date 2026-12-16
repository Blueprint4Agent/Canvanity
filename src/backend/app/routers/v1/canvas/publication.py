from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.common.community_errors import AssetErrorCode, CanvasErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import CanvasRevision, RequestModel
from app.routers.common.responses import (
    CanvasDocumentValidationErrorResponse,
    CanvasPublicationInfo,
)
from app.usecases.canvas.publish_canvas import Input as PublishCanvasInput, PublishCanvas
from app.usecases.canvas.unpublish_canvas import Input as UnpublishCanvasInput, UnpublishCanvas

from .responses import READ_CODES, WRITE_CODES


class CanvasUnpublishForm(RequestModel):
    expected_publication_revision: CanvasRevision


class CanvasPublishForm(CanvasUnpublishForm):
    expected_metadata_revision: CanvasRevision
    expected_document_revision: CanvasRevision


class CanvasPublicationMutationResponse(BaseModel):
    metadata_revision: int
    document_revision: int
    publication_revision: int
    publication: CanvasPublicationInfo | None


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
    return (
        await operation.execute(
            PublishCanvasInput(
                user.id,
                canvas_id,
                expected_metadata_revision=form.expected_metadata_revision,
                expected_document_revision=form.expected_document_revision,
                expected_publication_revision=form.expected_publication_revision,
            )
        )
    ).value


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
        await operation.execute(
            UnpublishCanvasInput(
                user.id, canvas_id, expected_publication_revision=form.expected_publication_revision
            )
        )
    ).value
