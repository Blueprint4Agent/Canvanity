from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.common.community_errors import AssetErrorCode, CanvasErrorCode
from app.common.domain.community.canvas_document import CanvasContent
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.uploads import CanvasDocumentRoute
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import CanvasRevisionForm
from app.routers.common.responses import (
    CanvasDocumentValidationErrorResponse,
    CanvasPublicationInfo,
)
from app.usecases.canvas.get_canvas_document import (
    GetCanvasDocument,
    Input as GetCanvasDocumentInput,
)
from app.usecases.canvas.save_canvas_document import (
    Input as SaveCanvasDocumentInput,
    SaveCanvasDocument,
)

from .responses import READ_CODES, READ_ERRORS


class CanvasDocumentSaveForm(CanvasRevisionForm):
    """Expected revision belongs to the draft document, independently of metadata."""

    document: CanvasContent


class CanvasPublicationDocumentResponse(CanvasPublicationInfo):
    document: CanvasContent
    revision: int
    view: Literal["publication"] = "publication"


class CanvasDocumentResponse(BaseModel):
    document: CanvasContent
    revision: int
    view: Literal["draft"] = "draft"


class CanvasDocumentSaveResponse(BaseModel):
    revision: int
    view: Literal["draft"] = "draft"


router = APIRouter()

document_router = APIRouter(route_class=CanvasDocumentRoute)


@router.get(
    "/canvases/{canvas_id}/document",
    response_model=CanvasDocumentResponse | CanvasPublicationDocumentResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas_document(
    canvas_id: UUID,
    response: Response,
    view: Literal["draft", "publication"] | None = None,
    *,
    user: OptionalTokenUser,
    operation: GetCanvasDocument,
) -> CanvasDocumentResponse | CanvasPublicationDocumentResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            GetCanvasDocumentInput(user.id if user else None, canvas_id, view=view)
        )
    ).value


@document_router.put(
    "/canvases/{canvas_id}/document",
    response_model=CanvasDocumentSaveResponse,
    responses=error_responses(
        *READ_CODES,
        CanvasErrorCode.FORBIDDEN,
        CanvasErrorCode.INVALID_STATE,
        CanvasErrorCode.DOCUMENT_CONFLICT,
        CanvasErrorCode.DOCUMENT_TOO_LARGE,
        AssetErrorCode.INVALID_REFERENCE,
        extra={
            status.HTTP_422_UNPROCESSABLE_CONTENT: {
                "model": CanvasDocumentValidationErrorResponse,
                "description": "Request validation failed.",
            }
        },
    ),
)
@inject
async def save_canvas_document(
    canvas_id: UUID,
    form: CanvasDocumentSaveForm,
    response: Response,
    *,
    user: SessionUser,
    operation: SaveCanvasDocument,
) -> CanvasDocumentSaveResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            SaveCanvasDocumentInput(
                user.id, canvas_id, expected_revision=form.expected_revision, document=form.document
            )
        )
    ).value
