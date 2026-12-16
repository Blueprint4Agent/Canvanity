from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.common.community.form_fields import MAX_INT32, AuditReason

MAX_BOARD_REVISION = MAX_INT32
MAX_BOARD_MEDIA_ASSETS = 200
MAX_PENDING_BOARD_MEDIA = 8


class BoardMediaSlot(StrEnum):
    AVATAR = "avatar"
    COVER = "cover"


def now() -> datetime:
    return datetime.now(UTC)


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class BoardMediaSummary(BaseModel):
    id: UUID
    content_type: Literal["image/webp"]
    byte_size: int
    width: int
    height: int
    frame_count: int
    created_at: datetime
    url: str


class BoardMediaChangeForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0, le=MAX_BOARD_REVISION, strict=True)
    reason: AuditReason


class BoardMediaMultipartError(BaseModel):
    detail: str


class BoardMediaUpdateResponse(BaseModel):
    board_id: UUID
    slot: BoardMediaSlot
    media: BoardMediaSummary | None
    board_revision: int
    changed: bool


class BoardMediaAuditChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot: BoardMediaSlot
    before_asset_id: UUID | None
    after_asset_id: UUID | None
    before_revision: int
    after_revision: int
