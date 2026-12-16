from dataclasses import dataclass
from typing import Literal

from .board import BoardSummary, MembershipSummary, ShelfSummary
from .board_layout_document import BoardLayoutDocument
from .board_media import BoardMediaSummary
from .board_policy import GradeSummary
from .canvas_feed import CanvasFeedItem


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
class BoardHomeResponse:
    board: BoardSummary
    rules: str
    membership: MembershipSummary | None
    grades: list[GradeSummary]
    shelves: list[ShelfSummary]
    layout: BoardLayoutDocument
    layout_revision: int
    widget_data: list[BoardWidgetData]
    can_manage_media: bool = False
