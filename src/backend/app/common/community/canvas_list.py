import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.community.canvas import CanvasResponse


class CanvasListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["draft", "trashed", "all"] = "draft"
    publication: Literal["all", "published", "unpublished"] = "all"
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    sort: Literal["last_modified"] = "last_modified"
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=2048)


class CanvasListItem(CanvasResponse):
    document_updated_at: datetime
    last_modified_at: datetime
    trash_expires_at: datetime | None
    trash_expired: bool


class CanvasListResponse(BaseModel):
    items: list[CanvasListItem]
    as_of: datetime
    next_cursor: str | None = None


class CanvasListCursor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    v: int
    domain: Literal["canvas-owner-list"]
    user_id: int = Field(gt=0)
    sort: Literal["last_modified"]
    filter_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    last_modified_at: datetime
    canvas_id: UUID

    @field_validator("v")
    @classmethod
    def version_one(cls, value: int) -> int:
        if value != 1:
            raise ValueError("Unsupported cursor version.")
        return value

    @field_validator("last_modified_at", mode="before")
    @classmethod
    def utc_timestamp(cls, value: object) -> object:
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)", value
        ):
            raise ValueError("Cursor timestamp must be an explicit UTC RFC3339 string.")
        return datetime.fromisoformat(value)
