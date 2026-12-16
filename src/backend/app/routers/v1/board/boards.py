from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_fields import (
    BOARD_SETTING_FIELDS,
    MAX_BOARD_INTERESTS,
    MAX_RULES_LENGTH,
    MAX_SLUG_LENGTH,
    MIN_SLUG_LENGTH,
    normalize_interest_ids,
    normalize_slug,
    validate_join_policy,
)
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_policy import BoardJoinPolicy, BoardVisibility
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import (
    AuditReason,
    BoardName,
    BoardRevision,
    BoardTextForm,
    BoardUserId,
    Description,
    RequestModel,
    Slug,
    patch_schema,
)
from app.routers.common.responses import (
    BoardMediaSummary,
    CanvasFeedItem,
    GradeSummary,
    MembershipSummary,
    ShelfSummary,
)
from app.usecases.board.create_board import CreateBoard, Input as CreateBoardInput
from app.usecases.board.delete_empty_board import DeleteEmptyBoard, Input as DeleteEmptyBoardInput
from app.usecases.board.get_board_home import GetBoardHome, Input as GetBoardHomeInput
from app.usecases.board.list_boards import Input as ListBoardsInput, ListBoards
from app.usecases.board.transfer_board_ownership import (
    Input as TransferBoardOwnershipInput,
    TransferBoardOwnership,
)
from app.usecases.board.update_board import Input as UpdateBoardInput, UpdateBoard

from .responses import READ_ERRORS

BoardSlug = Annotated[Slug, AfterValidator(lambda value: normalize_slug(value, board=True))]


InterestIds = Annotated[
    list[str], Field(max_length=MAX_BOARD_INTERESTS), AfterValidator(normalize_interest_ids)
]


class BoardCreateForm(BoardTextForm):
    name: BoardName
    slug: BoardSlug
    description: Description = ""
    interest_ids: InterestIds = Field(default_factory=list)
    visibility: BoardVisibility = "public"
    join_policy: BoardJoinPolicy = "open"

    @model_validator(mode="after")
    def private_join(self):
        validate_join_policy(self.visibility, self.join_policy)
        return self


class BoardDeleteForm(RequestModel):
    expected_revision: BoardRevision
    confirm_slug: str = Field(min_length=MIN_SLUG_LENGTH, max_length=MAX_SLUG_LENGTH)


class BoardOwnershipTransferForm(RequestModel):
    expected_revision: BoardRevision
    target_user_id: BoardUserId
    reason: AuditReason


class BoardOwnershipTransferResponse(BaseModel):
    board_id: UUID
    previous_owner_id: int
    owner_id: int
    board_revision: int


class BoardSummary(BaseModel):
    id: UUID
    owner_id: int
    slug: str
    name: str
    description: str
    visibility: BoardVisibility
    join_policy: BoardJoinPolicy
    status: Literal["active", "archived", "suspended"]
    revision: int
    interest_ids: list[str]
    created_at: datetime
    avatar_asset_id: UUID | None = None
    cover_asset_id: UUID | None = None
    avatar: BoardMediaSummary | None = None
    cover: BoardMediaSummary | None = None


class BoardPageResponse(BaseModel):
    items: list[BoardSummary]
    next_cursor: str | None = None


def _board_patch_schema(schema: dict) -> None:
    patch_schema(schema, BOARD_SETTING_FIELDS)


class BoardSettingsPatchForm(BoardTextForm):
    model_config = ConfigDict(json_schema_extra=_board_patch_schema)
    expected_revision: BoardRevision
    reason: AuditReason
    name: BoardName | SkipJsonSchema[None] = None
    description: Description | SkipJsonSchema[None] = None
    rules: Annotated[str, Field(max_length=MAX_RULES_LENGTH)] | SkipJsonSchema[None] = None
    interest_ids: InterestIds | SkipJsonSchema[None] = None
    visibility: BoardVisibility | SkipJsonSchema[None] = None
    join_policy: BoardJoinPolicy | SkipJsonSchema[None] = None
    status: Literal["active", "archived"] | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set & set(BOARD_SETTING_FIELDS)
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Provide at least one non-null board setting.")
        return self


class BoardUpdateResponse(BaseModel):
    board: BoardSummary
    rules: str
    board_revision: int


class BoardIntroData(BaseModel):
    id: str
    type: Literal["board_intro"] = "board_intro"
    board: BoardSummary
    rules: str


class BoardCoverData(BaseModel):
    id: str
    type: Literal["board_cover"] = "board_cover"
    media: BoardMediaSummary | None = None


class ShelfNavigationData(BaseModel):
    id: str
    type: Literal["shelf_navigation"] = "shelf_navigation"
    shelves: list[ShelfSummary]


class CanvasCollectionData(BaseModel):
    id: str
    type: Literal["canvas_collection"] = "canvas_collection"
    items: list[CanvasFeedItem] = Field(max_length=20)


BoardWidgetData = Annotated[
    BoardIntroData | BoardCoverData | ShelfNavigationData | CanvasCollectionData,
    Field(discriminator="type"),
]


class BoardHomeResponse(BaseModel):
    board: BoardSummary
    rules: str
    membership: MembershipSummary | None
    grades: list[GradeSummary]
    shelves: list[ShelfSummary]
    layout: BoardLayoutDocument
    layout_revision: int
    widget_data: list[BoardWidgetData] = Field(max_length=100)
    can_manage_media: bool = False


router = APIRouter()


@router.get(
    "",
    openapi_extra={"security": [{}]},
    response_model=BoardPageResponse,
    responses=error_responses(BoardErrorCode.INVALID_CURSOR, BoardErrorCode.UNAVAILABLE),
)
@inject
async def list_boards(
    response: Response,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=2048),
    q: str = Query(default="", max_length=200),
    interest_id: str | None = Query(default=None, max_length=40),
    mine: bool = False,
    *,
    user: OptionalTokenUser,
    operation: ListBoards,
) -> BoardPageResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListBoardsInput(
                user.id if user else None,
                limit=limit,
                cursor=cursor,
                q=q.strip(),
                interest_id=interest_id,
                mine=mine,
            )
        )
    ).value


@router.post(
    "",
    response_model=BoardSummary,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        BoardErrorCode.SLUG_TAKEN,
        BoardErrorCode.LIMIT_REACHED,
        BoardErrorCode.INVALID_INTEREST,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def create_board(
    form: BoardCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateBoard,
) -> BoardSummary:
    board = (
        await operation.execute(
            CreateBoardInput(
                user.id,
                name=form.name,
                slug=form.slug,
                description=form.description,
                interest_ids=form.interest_ids,
                visibility=form.visibility,
                join_policy=form.join_policy,
            )
        )
    ).value
    response.headers["Location"] = f"/api/v1/boards/{board.id}"
    response.headers["Cache-Control"] = "private, no-store"
    return board


@router.get(
    "/by-slug/{slug}",
    openapi_extra={"security": [{}]},
    response_model=BoardHomeResponse,
    responses=READ_ERRORS,
)
@inject
async def home_by_slug(
    slug: str,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetBoardHome,
) -> BoardHomeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetBoardHomeInput(user.id if user else None, slug=slug))).value


@router.get(
    "/{board_id}",
    openapi_extra={"security": [{}]},
    response_model=BoardHomeResponse,
    responses=READ_ERRORS,
)
@router.get(
    "/{board_id}/home",
    openapi_extra={"security": [{}]},
    response_model=BoardHomeResponse,
    responses=READ_ERRORS,
)
@inject
async def board_home(
    board_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetBoardHome,
) -> BoardHomeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(GetBoardHomeInput(user.id if user else None, board_id=board_id))
    ).value


@router.patch(
    "/{board_id}",
    response_model=BoardUpdateResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.INVALID_INTEREST,
        BoardErrorCode.INVALID_SETTINGS,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def update_board(
    board_id: UUID,
    form: BoardSettingsPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: UpdateBoard,
) -> BoardUpdateResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            UpdateBoardInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                name=form.name,
                description=form.description,
                rules=form.rules,
                interest_ids=form.interest_ids,
                visibility=form.visibility,
                join_policy=form.join_policy,
                status=form.status,
            )
        )
    ).value


@router.delete(
    "/{board_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.DELETE_CONFIRMATION,
        BoardErrorCode.NOT_EMPTY,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def delete_empty_board(
    board_id: UUID,
    form: BoardDeleteForm,
    *,
    user: SessionUser,
    operation: DeleteEmptyBoard,
) -> None:
    await operation.execute(
        DeleteEmptyBoardInput(
            user.id,
            board_id,
            expected_revision=form.expected_revision,
            confirm_slug=form.confirm_slug,
        )
    )


@router.post(
    "/{board_id}/ownership-transfer",
    response_model=BoardOwnershipTransferResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.INVALID_OWNERSHIP_TARGET,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def transfer_board_ownership(
    board_id: UUID,
    form: BoardOwnershipTransferForm,
    response: Response,
    *,
    user: SessionUser,
    operation: TransferBoardOwnership,
) -> BoardOwnershipTransferResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            TransferBoardOwnershipInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                target_user_id=form.target_user_id,
            )
        )
    ).value
