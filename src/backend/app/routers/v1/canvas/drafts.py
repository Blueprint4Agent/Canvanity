from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.common.community_errors import CanvasErrorCode
from app.common.domain.community.canvas_fields import CanvasVisibility
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import CanvasSummary, CanvasTagFields, CanvasTitle
from app.routers.common.responses import (
    CanvasCapabilities,
    CanvasMetadataValidationErrorResponse,
    CanvasPublicationInfo,
    CanvasPublicationMetadata,
    CanvasResponse,
)
from app.usecases.canvas.create_canvas import CreateCanvas, Input as CreateCanvasInput
from app.usecases.canvas.get_canvas import GetCanvas, Input as GetCanvasInput

from .responses import READ_CODES, READ_ERRORS


class CanvasCreateForm(CanvasTagFields):
    shelf_id: UUID
    title: CanvasTitle
    summary: CanvasSummary = ""
    visibility: CanvasVisibility = "members"


class CanvasPublicationResponse(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    view: Literal["publication"] = "publication"
    capabilities: CanvasCapabilities


CanvasGetResponse = CanvasResponse | CanvasPublicationResponse


router = APIRouter(dependencies=[Depends(private_no_store)])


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
    result = (
        await operation.execute(
            CreateCanvasInput(
                user.id,
                board_id,
                shelf_id=form.shelf_id,
                title=form.title,
                summary=form.summary,
                visibility=form.visibility,
                tag_ids=form.tag_ids,
            )
        )
    ).value
    response.headers["Location"] = f"/api/v1/canvases/{result.canvas.id}"
    return CanvasResponse.model_validate(result)


@router.get(
    "/canvases/{canvas_id}",
    response_model=CanvasGetResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas(
    canvas_id: UUID,
    view: Literal["draft", "publication"] | None = None,
    *,
    user: OptionalTokenUser,
    operation: GetCanvas,
) -> CanvasGetResponse:
    output = await operation.execute(
        GetCanvasInput(user.id if user else None, canvas_id, view=view)
    )
    if output.value.view == "publication":
        return CanvasPublicationResponse.model_validate(output.value)
    return CanvasResponse.model_validate(output.value)
