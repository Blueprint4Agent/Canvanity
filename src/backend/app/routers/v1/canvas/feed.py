from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.canvas import CanvasMetadataValidationErrorResponse
from app.routers.common.canvas_feed import CanvasFeedFilters, CanvasFeedQuery, CanvasFeedResponse
from app.routers.common.canvas_list import CanvasListQuery, CanvasListResponse
from app.usecases.canvas.list_canvas_feed import Input as ListCanvasFeedInput, ListCanvasFeed
from app.usecases.canvas.list_my_canvases import Input as ListMyCanvasesInput, ListMyCanvases

from .responses import READ_CODES

router = APIRouter()

FEED_ERRORS = error_responses(
    *READ_CODES,
    CanvasErrorCode.INVALID_CURSOR,
    extra={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": CanvasMetadataValidationErrorResponse}},
)


@router.get("/me/canvases", response_model=CanvasListResponse, responses=FEED_ERRORS)
@inject
async def list_my_canvases(
    query: Annotated[CanvasListQuery, Query()],
    response: Response,
    *,
    user: SessionUser,
    operation: ListMyCanvases,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ListMyCanvasesInput(user.id, query.to_domain()))).value


@router.get("/me/subscriptions/canvases", response_model=CanvasFeedResponse, responses=FEED_ERRORS)
@inject
async def list_subscribed_canvases(
    query: Annotated[CanvasFeedFilters, Query()],
    response: Response,
    *,
    user: SessionUser,
    operation: ListCanvasFeed,
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id,
                query.to_domain(),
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
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id if user else None,
                query.to_domain(board_id=query.board_id, shelf_id=query.shelf_id),
                scope="plaza",
            )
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
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id if user else None,
                query.to_domain(board_id=board_id),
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
):
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListCanvasFeedInput(
                user.id if user else None,
                query.to_domain(shelf_id=shelf_id),
                scope=f"shelf:{shelf_id}",
            )
        )
    ).value
