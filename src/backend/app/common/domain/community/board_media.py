from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from .board_policy import BoardMediaSlot
from .form_fields import MAX_INT32

MAX_BOARD_REVISION = MAX_INT32
MAX_BOARD_MEDIA_ASSETS = 200
MAX_PENDING_BOARD_MEDIA = 8


def now() -> datetime:
    return datetime.now(UTC)


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMediaSummary:
    id: UUID
    content_type: Literal["image/webp"]
    byte_size: int
    width: int
    height: int
    frame_count: int
    created_at: datetime
    url: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMediaChangeForm:
    expected_revision: int
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMediaUpdateResponse:
    board_id: UUID
    slot: BoardMediaSlot
    media: BoardMediaSummary | None
    board_revision: int
    changed: bool
