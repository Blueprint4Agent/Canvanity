from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from app.common.domain.community.canvas import CanvasResponse

from .canvas_cursor import cursor_fields


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListQuery:
    status: Literal["draft", "trashed", "all"] = "draft"
    publication: Literal["all", "published", "unpublished"] = "all"
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    sort: Literal["last_modified"] = "last_modified"
    limit: int = 20
    cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListItem(CanvasResponse):
    document_updated_at: datetime
    last_modified_at: datetime
    trash_expires_at: datetime | None
    trash_expired: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListResponse:
    items: list[CanvasListItem]
    as_of: datetime
    next_cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListCursor:
    v: int
    domain: Literal["canvas-owner-list"]
    user_id: int
    sort: Literal["last_modified"]
    filter_hash: str
    last_modified_at: datetime
    canvas_id: UUID

    @classmethod
    def parse(cls, data: dict) -> "CanvasListCursor":
        last_modified_at, canvas_id = cursor_fields(cls, data, "last_modified_at")
        if data["domain"] != "canvas-owner-list" or data["sort"] != "last_modified":
            raise ValueError("Unexpected owner-list cursor domain or sort.")
        if type(data["user_id"]) is not int or data["user_id"] <= 0:
            raise ValueError("Invalid cursor owner.")
        return cls(**{**data, "last_modified_at": last_modified_at, "canvas_id": canvas_id})
