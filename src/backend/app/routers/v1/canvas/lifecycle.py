from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from pydantic import ConfigDict, model_validator

from app.common.community_errors import CanvasErrorCode
from app.common.domain.community.canvas_fields import CANVAS_PATCH_FIELDS, CanvasVisibility
from app.http.dependencies.authentication import SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import (
    CanvasRevisionForm,
    CanvasSummary,
    CanvasTagFields,
    CanvasTitle,
)
from app.routers.common.responses import CanvasMetadataValidationErrorResponse, CanvasResponse
from app.usecases.canvas.change_canvas import ChangeCanvas, Input as ChangeCanvasInput
from app.usecases.canvas.restore_canvas import Input as RestoreCanvasInput, RestoreCanvas
from app.usecases.canvas.trash_canvas import Input as TrashCanvasInput, TrashCanvas

from .responses import WRITE_CODES


class CanvasPatchForm(CanvasRevisionForm, CanvasTagFields):
    @staticmethod
    def _canvas_patch_schema(schema: dict) -> None:
        for field in CANVAS_PATCH_FIELDS:
            schema["properties"][field].pop("default", None)
        schema["allOf"] = [{"anyOf": [{"required": [field]} for field in CANVAS_PATCH_FIELDS]}]

    model_config = ConfigDict(json_schema_extra=_canvas_patch_schema)
    title: CanvasTitle = None
    summary: CanvasSummary = None
    shelf_id: UUID = None
    visibility: CanvasVisibility = None

    @model_validator(mode="after")
    def at_least_one_change(self):
        if not self.model_fields_set.intersection(CANVAS_PATCH_FIELDS):
            raise ValueError("Provide at least one canvas metadata field to change.")
        return self


router = APIRouter(dependencies=[Depends(private_no_store)])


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
    *,
    user: SessionUser,
    operation: ChangeCanvas,
) -> CanvasResponse:
    output = await operation.execute(
        ChangeCanvasInput(
            user.id,
            canvas_id,
            expected_revision=form.expected_revision,
            title=form.title,
            summary=form.summary,
            shelf_id=form.shelf_id,
            visibility=form.visibility,
            tag_ids=form.tag_ids if "tag_ids" in form.model_fields_set else None,
        )
    )
    return CanvasResponse.model_validate(output.value)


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
        (
            await operation.execute(
                TrashCanvasInput(user.id, canvas_id, expected_revision=form.expected_revision)
            )
        ).value
    )


@router.post(
    "/canvases/{canvas_id}/restore",
    response_model=CanvasResponse,
    responses=error_responses(*WRITE_CODES, CanvasErrorCode.RESTORE_EXPIRED),
)
@inject
async def restore_canvas(
    canvas_id: UUID,
    form: CanvasRevisionForm,
    *,
    user: SessionUser,
    operation: RestoreCanvas,
) -> CanvasResponse:
    output = await operation.execute(
        RestoreCanvasInput(user.id, canvas_id, expected_revision=form.expected_revision)
    )
    return CanvasResponse.model_validate(output.value)
