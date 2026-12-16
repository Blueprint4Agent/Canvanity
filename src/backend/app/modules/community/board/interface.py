from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from app.common.domain.community.board_fields import MAX_BOARD_USER_ID
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_policy import BoardJoinPolicy, BoardVisibility
from app.modules.community.common.domain.values import AuditedChange, Revision
from app.modules.community.common.interface import (
    BoardCreateCommand,
    BoardMediaSummary,
    BoardSettingsPatchCommand,
    CanvasFeedItem,
    GradeSummary,
    MembershipSummary,
    ShelfSummary,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardDeleteCommand:
    expected_revision: int
    confirm_slug: str

    def __post_init__(self) -> None:
        Revision(self.expected_revision)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardOwnershipTransferCommand(AuditedChange):
    target_user_id: int

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if (
            type(self.target_user_id) is not int
            or not 1 <= self.target_user_id <= MAX_BOARD_USER_ID
        ):
            raise ValueError("Invalid user ID.")


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardOwnershipTransferResult:
    board_id: UUID
    previous_owner_id: int
    owner_id: int
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardSummary:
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


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPageResult:
    items: list[BoardSummary]
    next_cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardUpdateResult:
    board: BoardSummary
    rules: str
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardIntroData:
    id: str
    type: Literal["board_intro"] = "board_intro"
    board: BoardSummary
    rules: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardCoverData:
    id: str
    type: Literal["board_cover"] = "board_cover"
    media: BoardMediaSummary | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfNavigationData:
    id: str
    type: Literal["shelf_navigation"] = "shelf_navigation"
    shelves: list[ShelfSummary]


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasCollectionData:
    id: str
    type: Literal["canvas_collection"] = "canvas_collection"
    items: list[CanvasFeedItem]


BoardWidgetData = BoardIntroData | BoardCoverData | ShelfNavigationData | CanvasCollectionData


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardHomeResult:
    board: BoardSummary
    rules: str
    membership: MembershipSummary | None
    grades: list[GradeSummary]
    shelves: list[ShelfSummary]
    layout: BoardLayoutDocument
    layout_revision: int
    widget_data: list[BoardWidgetData]
    can_manage_media: bool = False


class BoardModule(Protocol):
    async def create(self, user_id: int, form: BoardCreateCommand) -> BoardSummary: ...
    async def update(
        self, user_id: int, board_id: UUID, form: BoardSettingsPatchCommand
    ) -> BoardUpdateResult: ...
    async def list(
        self,
        user_id: int | None,
        *,
        limit: int,
        cursor: str | None,
        q: str,
        interest_id: str | None,
        mine: bool,
    ) -> BoardPageResult: ...
    async def home(
        self, user_id: int | None, *, board_id: UUID | None = None, slug: str | None = None
    ) -> BoardHomeResult: ...
    async def transfer_ownership(
        self, user_id: int, board_id: UUID, form: BoardOwnershipTransferCommand
    ) -> BoardOwnershipTransferResult: ...
    async def delete_board(
        self, user_id: int, board_id: UUID, form: BoardDeleteCommand
    ) -> None: ...
