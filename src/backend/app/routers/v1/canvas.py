from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.common.community.canvas import (
    CanvasCreateForm,
    CanvasDocumentResponse,
    CanvasDocumentSaveForm,
    CanvasDocumentSaveResponse,
    CanvasDocumentValidationErrorResponse,
    CanvasLikeResponse,
    CanvasMetadataValidationErrorResponse,
    CanvasPatchForm,
    CanvasPublicationDocumentResponse,
    CanvasPublicationMutationResponse,
    CanvasPublicationResponse,
    CanvasPublishForm,
    CanvasResponse,
    CanvasRevisionForm,
    CanvasUnpublishForm,
)
from app.common.community.canvas_comment import (
    CommentCreateForm,
    CommentPage,
    CommentPatchForm,
    CommentQuery,
    CommentResponse,
    CommentRevisionForm,
)
from app.common.community.canvas_feed import CanvasFeedFilters, CanvasFeedQuery, CanvasFeedResponse
from app.common.community.canvas_list import CanvasListQuery, CanvasListResponse
from app.common.community.canvas_stats import CanvasStatsResponse, CanvasViewResponse
from app.common.community.errors import AssetErrorCode, CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.uploads import CanvasDocumentRoute
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.canvas.change_canvas import ChangeCanvas, Input as ChangeCanvasInput
from app.usecases.canvas.change_canvas_comment import (
    ChangeCanvasComment,
    Input as ChangeCanvasCommentInput,
)
from app.usecases.canvas.create_canvas import CreateCanvas, Input as CreateCanvasInput
from app.usecases.canvas.create_canvas_comment import (
    CreateCanvasComment,
    Input as CreateCanvasCommentInput,
)
from app.usecases.canvas.get_canvas import GetCanvas, Input as GetCanvasInput
from app.usecases.canvas.get_canvas_comment import GetCanvasComment, Input as GetCanvasCommentInput
from app.usecases.canvas.get_canvas_document import (
    GetCanvasDocument,
    Input as GetCanvasDocumentInput,
)
from app.usecases.canvas.get_canvas_like import GetCanvasLike, Input as GetCanvasLikeInput
from app.usecases.canvas.get_canvas_stats import GetCanvasStats, Input as GetCanvasStatsInput
from app.usecases.canvas.list_canvas_comments import (
    Input as ListCanvasCommentsInput,
    ListCanvasComments,
)
from app.usecases.canvas.list_canvas_feed import Input as ListCanvasFeedInput, ListCanvasFeed
from app.usecases.canvas.list_my_canvases import Input as ListMyCanvasesInput, ListMyCanvases
from app.usecases.canvas.publish_canvas import Input as PublishCanvasInput, PublishCanvas
from app.usecases.canvas.record_canvas_view import Input as RecordCanvasViewInput, RecordCanvasView
from app.usecases.canvas.restore_canvas import Input as RestoreCanvasInput, RestoreCanvas
from app.usecases.canvas.save_canvas_document import (
    Input as SaveCanvasDocumentInput,
    SaveCanvasDocument,
)
from app.usecases.canvas.set_canvas_like import Input as SetCanvasLikeInput, SetCanvasLike
from app.usecases.canvas.trash_canvas import Input as TrashCanvasInput, TrashCanvas
from app.usecases.canvas.unpublish_canvas import Input as UnpublishCanvasInput, UnpublishCanvas

router = APIRouter()
document_router = APIRouter(route_class=CanvasDocumentRoute)
READ_CODES = (CanvasErrorCode.NOT_FOUND, CanvasErrorCode.UNAVAILABLE)
READ_ERRORS = error_responses(*READ_CODES)
WRITE_CODES = (*READ_CODES, CanvasErrorCode.FORBIDDEN, CanvasErrorCode.CONFLICT)
FEED_ERRORS = error_responses(
    *READ_CODES,
    CanvasErrorCode.INVALID_CURSOR,
    extra={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasMetadataValidationErrorResponse}},
)

COMMENT_ERRORS = error_responses(
    *READ_CODES,
    CanvasErrorCode.FORBIDDEN,
    CanvasErrorCode.INVALID_CURSOR,
    CanvasErrorCode.COMMENT_CONFLICT,
    extra={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasMetadataValidationErrorResponse}},
)


@router.get(
    "/canvases/{canvas_id}/stats",
    response_model=CanvasStatsResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas_stats(
    canvas_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetCanvasStats,
) -> CanvasStatsResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(GetCanvasStatsInput(user.id if user else None, canvas_id))
    ).value


@router.put("/canvases/{canvas_id}/view", response_model=CanvasViewResponse, responses=READ_ERRORS)
@inject
async def record_canvas_view(
    canvas_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: RecordCanvasView,
) -> CanvasViewResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(RecordCanvasViewInput(user.id, canvas_id))).value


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
) -> CommentPage:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasCommentsInput(user.id if user else None, canvas_id, query)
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
) -> CommentResponse:
    result = (await operation.execute(CreateCanvasCommentInput(user.id, canvas_id, form))).value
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
) -> CommentResponse:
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
) -> CommentResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(ChangeCanvasCommentInput(user.id, canvas_id, comment_id, form))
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
) -> CommentResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ChangeCanvasCommentInput(user.id, canvas_id, comment_id, form, delete=True)
        )
    ).value


@router.get(
    "/canvases/{canvas_id}/like",
    response_model=CanvasLikeResponse,
    responses=READ_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def get_canvas_like(
    canvas_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetCanvasLike,
) -> CanvasLikeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetCanvasLikeInput(user.id if user else None, canvas_id))).value


@router.put(
    "/canvases/{canvas_id}/like",
    response_model=CanvasLikeResponse,
    responses=error_responses(*READ_CODES, CanvasErrorCode.FORBIDDEN),
)
@inject
async def like_canvas(
    canvas_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: SetCanvasLike,
) -> CanvasLikeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(SetCanvasLikeInput(user.id, canvas_id, liked=True))).value


@router.delete(
    "/canvases/{canvas_id}/like",
    response_model=CanvasLikeResponse,
    responses=error_responses(*READ_CODES, CanvasErrorCode.FORBIDDEN),
)
@inject
async def unlike_canvas(
    canvas_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: SetCanvasLike,
) -> CanvasLikeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(SetCanvasLikeInput(user.id, canvas_id, liked=False))).value


@router.get("/me/canvases", response_model=CanvasListResponse, responses=FEED_ERRORS)
@inject
async def list_my_canvases(
    query: Annotated[CanvasListQuery, Query()],
    response: Response,
    *,
    user: SessionUser,
    operation: ListMyCanvases,
) -> CanvasListResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ListMyCanvasesInput(user.id, query))).value


@router.get("/me/subscriptions/canvases", response_model=CanvasFeedResponse, responses=FEED_ERRORS)
@inject
async def list_subscribed_canvases(
    query: Annotated[CanvasFeedFilters, Query()],
    response: Response,
    *,
    user: SessionUser,
    operation: ListCanvasFeed,
) -> CanvasFeedResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id,
                CanvasFeedQuery(**query.model_dump()),
                scope=f"subscriptions:{user.id}",
                subscribed=True,
            )
        )
    ).value


@router.get(
    "/canvases",
    response_model=CanvasFeedResponse,
    responses=FEED_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def list_canvases(
    query: Annotated[CanvasFeedQuery, Query()],
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: ListCanvasFeed,
) -> CanvasFeedResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(user.id if user else None, query, scope="plaza")
        )
    ).value


@router.get(
    "/boards/{board_id}/canvases",
    response_model=CanvasFeedResponse,
    responses=FEED_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def list_board_canvases(
    board_id: UUID,
    query: Annotated[CanvasFeedFilters, Query()],
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: ListCanvasFeed,
) -> CanvasFeedResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id if user else None,
                CanvasFeedQuery(**query.model_dump(), board_id=board_id),
                scope=f"board:{board_id}",
            )
        )
    ).value


@router.get(
    "/shelves/{shelf_id}/canvases",
    response_model=CanvasFeedResponse,
    responses=FEED_ERRORS,
    openapi_extra={"security": [{}]},
)
@inject
async def list_shelf_canvases(
    shelf_id: UUID,
    query: Annotated[CanvasFeedFilters, Query()],
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: ListCanvasFeed,
) -> CanvasFeedResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id if user else None,
                CanvasFeedQuery(**query.model_dump(), shelf_id=shelf_id),
                scope=f"shelf:{shelf_id}",
            )
        )
    ).value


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
    result = (await operation.execute(CreateCanvasInput(user.id, board_id, form))).value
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
    return (await operation.execute(PublishCanvasInput(user.id, canvas_id, form))).value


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
    return (await operation.execute(UnpublishCanvasInput(user.id, canvas_id, form))).value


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
    return (await operation.execute(SaveCanvasDocumentInput(user.id, canvas_id, form))).value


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
    return (await operation.execute(ChangeCanvasInput(user.id, canvas_id, form))).value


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
        (await operation.execute(TrashCanvasInput(user.id, canvas_id, form))).value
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
    return (await operation.execute(RestoreCanvasInput(user.id, canvas_id, form))).value


router.include_router(document_router)
