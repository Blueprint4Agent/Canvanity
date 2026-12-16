from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, BeforeValidator, Field, StringConstraints, model_validator

from app.common.community_errors import CanvasErrorCode
from app.common.domain.community.canvas_fields import (
    MAX_COMMENT_BODY_LENGTH,
    CommentStatus,
    validate_comment_edit,
)
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageSizeQuery
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import AuditReason, CanvasCursor, CanvasRevision, RequestModel
from app.routers.common.responses import CanvasMetadataValidationErrorResponse
from app.usecases.canvas.change_canvas_comment import (
    ChangeCanvasComment,
    Input as ChangeCanvasCommentInput,
)
from app.usecases.canvas.create_canvas_comment import (
    CreateCanvasComment,
    Input as CreateCanvasCommentInput,
)
from app.usecases.canvas.get_canvas_comment import GetCanvasComment, Input as GetCanvasCommentInput
from app.usecases.canvas.list_canvas_comments import (
    Input as ListCanvasCommentsInput,
    ListCanvasComments,
)

from .responses import READ_CODES

CommentText = Annotated[
    str,
    BeforeValidator(lambda value: value.strip() if isinstance(value, str) else value),
    Field(min_length=1, max_length=MAX_COMMENT_BODY_LENGTH),
]


# Moderation checks the raw length before trimming the reason.
CommentReason = Annotated[AuditReason, StringConstraints(strip_whitespace=False)]


class CommentCreateForm(RequestModel):
    body: CommentText


class CommentRevisionForm(RequestModel):
    expected_revision: CanvasRevision


class CommentPatchForm(CommentRevisionForm):
    body: CommentText | None = None
    status: Literal["visible", "hidden"] | None = None
    reason: CommentReason | None = None

    @model_validator(mode="after")
    def one_operation(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Change body, or moderate status with a reason.")
        validate_comment_edit(self.body, self.status, self.reason)
        if self.reason is not None:
            self.reason = self.reason.strip()
        return self


class CommentQuery(RequestModel):
    status: Literal["visible", "all"] = "visible"
    limit: PageSizeQuery = DEFAULT_PAGE_SIZE
    cursor: CanvasCursor | None = None


class CommentCapabilities(BaseModel):
    edit: bool
    delete: bool
    moderate: bool


class CommentResponse(BaseModel):
    id: UUID
    canvas_id: UUID
    author_id: int | None
    body: str | None
    status: CommentStatus
    revision: int
    created_at: datetime
    updated_at: datetime
    capabilities: CommentCapabilities


class CommentPage(BaseModel):
    items: list[CommentResponse]
    next_cursor: str | None = None
    can_create: bool


router = APIRouter()

COMMENT_ERRORS = error_responses(
    *READ_CODES,
    CanvasErrorCode.FORBIDDEN,
    CanvasErrorCode.INVALID_CURSOR,
    CanvasErrorCode.COMMENT_CONFLICT,
    extra={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasMetadataValidationErrorResponse}},
)


@router.get(
    "/canvases/{canvas_id}/comments",
    response_model=CommentPage,
    responses=COMMENT_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def list_canvas_comments(
    canvas_id: UUID,
    query: Annotated[CommentQuery, Query()],
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: ListCanvasComments,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasCommentsInput(
                user.id if user else None,
                canvas_id,
                status=query.status,
                limit=query.limit,
                cursor=query.cursor,
            )
        )
    ).value


@router.post(
    "/canvases/{canvas_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    responses=COMMENT_ERRORS,
)
@inject
async def create_canvas_comment(
    canvas_id: UUID,
    form: CommentCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateCanvasComment,
):
    result = (
        await operation.execute(CreateCanvasCommentInput(user.id, canvas_id, body=form.body))
    ).value
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Location"] = f"/api/v1/canvases/{canvas_id}/comments/{result.id}"
    return result


@router.get(
    "/canvases/{canvas_id}/comments/{comment_id}",
    response_model=CommentResponse,
    responses=COMMENT_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas_comment(
    canvas_id: UUID,
    comment_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetCanvasComment,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            GetCanvasCommentInput(user.id if user else None, canvas_id, comment_id)
        )
    ).value


@router.patch(
    "/canvases/{canvas_id}/comments/{comment_id}",
    response_model=CommentResponse,
    responses=COMMENT_ERRORS,
)
@inject
async def change_canvas_comment(
    canvas_id: UUID,
    comment_id: UUID,
    form: CommentPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeCanvasComment,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ChangeCanvasCommentInput(
                user.id,
                canvas_id,
                comment_id,
                expected_revision=form.expected_revision,
                body=form.body,
                status=form.status,
                reason=form.reason,
            )
        )
    ).value


@router.delete(
    "/canvases/{canvas_id}/comments/{comment_id}",
    response_model=CommentResponse,
    responses=COMMENT_ERRORS,
)
@inject
async def delete_canvas_comment(
    canvas_id: UUID,
    comment_id: UUID,
    form: CommentRevisionForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeCanvasComment,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ChangeCanvasCommentInput(
                user.id,
                canvas_id,
                comment_id,
                expected_revision=form.expected_revision,
                delete=True,
            )
        )
    ).value
