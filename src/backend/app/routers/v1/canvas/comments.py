from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.canvas import CanvasMetadataValidationErrorResponse
from app.routers.common.canvas_comment import (
    CommentCreateForm,
    CommentPage,
    CommentPatchForm,
    CommentQuery,
    CommentResponse,
    CommentRevisionForm,
)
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
            ListCanvasCommentsInput(user.id if user else None, canvas_id, query.to_domain())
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
        await operation.execute(CreateCanvasCommentInput(user.id, canvas_id, form.to_domain()))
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
            ChangeCanvasCommentInput(user.id, canvas_id, comment_id, form.to_domain())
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
            ChangeCanvasCommentInput(user.id, canvas_id, comment_id, form.to_domain(), delete=True)
        )
    ).value
