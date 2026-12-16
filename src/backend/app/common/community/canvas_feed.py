import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.community.canvas import CanvasPublicationInfo, CanvasPublicationMetadata


class CanvasFeedFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=20, ge=1, le=100)
    sort: Literal["latest"] = "latest"
    interest_id: str | None = Field(
        default=None, min_length=2, max_length=40, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    tag_id: UUID | None = None
    cursor: str | None = Field(default=None, min_length=1, max_length=2048)


class CanvasFeedQuery(CanvasFeedFilters):
    board_id: UUID | None = None
    shelf_id: UUID | None = None


class CanvasFeedLocation(BaseModel):
    id: UUID
    slug: str
    name: str


class CanvasFeedItem(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    board: CanvasFeedLocation
    shelf: CanvasFeedLocation
    view: Literal["publication"] = "publication"


class CanvasFeedResponse(BaseModel):
    items: list[CanvasFeedItem]
    next_cursor: str | None = None


class CanvasFeedCursor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    v: int
    domain: Literal["canvas-publication-feed"]
    scope: str = Field(min_length=1, max_length=80)
    sort: Literal["latest"]
    filter_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    published_at: datetime
    canvas_id: UUID

    @field_validator("v")
    @classmethod
    def version_one(cls, value: int) -> int:
        if value != 1:
            raise ValueError("Unsupported cursor version.")
        return value

    @field_validator("published_at", mode="before")
    @classmethod
    def utc_timestamp(cls, value: object) -> object:
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)", value
        ):
            raise ValueError("Cursor timestamp must be an explicit UTC RFC3339 string.")
        return datetime.fromisoformat(value)


@dataclass(frozen=True)
class CanvasFeedRows:
    account_active: bool
    scope_readable: bool
    items: list[CanvasFeedItem]
