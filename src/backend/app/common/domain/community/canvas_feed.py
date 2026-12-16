from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from app.common.domain.community.canvas import CanvasPublicationInfo, CanvasPublicationMetadata

from .canvas_cursor import cursor_fields


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedFilters:
    limit: int = 20
    sort: Literal["latest"] = "latest"
    interest_id: str | None = None
    tag_id: UUID | None = None
    cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedQuery(CanvasFeedFilters):
    board_id: UUID | None = None
    shelf_id: UUID | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedLocation:
    id: UUID
    slug: str
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedItem(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    board: CanvasFeedLocation
    shelf: CanvasFeedLocation
    view: Literal["publication"] = "publication"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedResponse:
    items: list[CanvasFeedItem]
    next_cursor: str | None = None


@dataclass(frozen=True, slots=True)
class CanvasFeedRows:
    account_active: bool
    scope_readable: bool
    items: list[CanvasFeedItem]


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedCursor:
    v: int
    domain: Literal["canvas-publication-feed"]
    scope: str
    sort: Literal["latest"]
    filter_hash: str
    published_at: datetime
    canvas_id: UUID

    @classmethod
    def parse(cls, data: dict) -> "CanvasFeedCursor":
        published_at, canvas_id = cursor_fields(cls, data, "published_at")
        if data["domain"] != "canvas-publication-feed" or data["sort"] != "latest":
            raise ValueError("Unexpected feed cursor domain or sort.")
        if not isinstance(data["scope"], str) or not 1 <= len(data["scope"]) <= 80:
            raise ValueError("Invalid feed cursor scope.")
        return cls(**{**data, "published_at": published_at, "canvas_id": canvas_id})
