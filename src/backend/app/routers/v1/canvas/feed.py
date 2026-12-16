from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageSizeQuery
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import CanvasCursor, InterestSlug, RequestModel
from app.routers.common.responses import (
    CanvasFeedItem,
    CanvasMetadataValidationErrorResponse,
    CanvasResponse,
)
from app.usecases.canvas.list_canvas_feed import Input as ListCanvasFeedInput, ListCanvasFeed
from app.usecases.canvas.list_my_canvases import Input as ListMyCanvasesInput, ListMyCanvases

from .responses import READ_CODES


class CanvasFeedFilters(RequestModel):
    limit: PageSizeQuery = DEFAULT_PAGE_SIZE
    sort: Literal["latest"] = "latest"
    interest_id: InterestSlug | None = None
    tag_id: UUID | None = None
    cursor: CanvasCursor | None = None


class CanvasFeedQuery(CanvasFeedFilters):
    board_id: UUID | None = None
    shelf_id: UUID | None = None


class CanvasFeedResponse(BaseModel):
    items: list[CanvasFeedItem]
    next_cursor: str | None = None


class CanvasListQuery(RequestModel):
    status: Literal["draft", "trashed", "all"] = "draft"
    publication: Literal["all", "published", "unpublished"] = "all"
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    sort: Literal["last_modified"] = "last_modified"
    limit: PageSizeQuery = DEFAULT_PAGE_SIZE
    cursor: CanvasCursor | None = None


class CanvasListItem(CanvasResponse):
    document_updated_at: datetime
    last_modified_at: datetime
    trash_expires_at: datetime | None
    trash_expired: bool


class CanvasListResponse(BaseModel):
    items: list[CanvasListItem]
    as_of: datetime
    next_cursor: str | None = None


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
    return (
        await operation.execute(
            ListMyCanvasesInput(
                user.id,
                status=query.status,
                publication=query.publication,
                board_id=query.board_id,
                shelf_id=query.shelf_id,
                sort=query.sort,
                limit=query.limit,
                cursor=query.cursor,
            )
        )
    ).value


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
                **query.model_dump(),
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
                **query.model_dump(),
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
                board_id=board_id,
                **query.model_dump(),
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
                shelf_id=shelf_id,
                **query.model_dump(),
                scope=f"shelf:{shelf_id}",
            )
        )
    ).value
