"""캔버스·댓글의 HTTP 입력과 도메인이 공유하는 필드 규칙."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from .tag import MAX_CANVAS_TAGS

CANVAS_FIELDS = ("title", "summary", "shelf_id", "visibility")
CANVAS_PATCH_FIELDS = (*CANVAS_FIELDS, "tag_ids")
CanvasStatus = Literal["draft", "trashed"]
CanvasVisibility = Literal["public", "members"]


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


CommentStatus = Literal["visible", "hidden", "deleted"]
MAX_CANVAS_TITLE_LENGTH = 200
MAX_CANVAS_SUMMARY_LENGTH = 500
MAX_COMMENT_BODY_LENGTH = 5000


def _text(value: str, minimum: int, maximum: int) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected text.")
    normalized = value.strip()
    if not minimum <= len(normalized) <= maximum:
        raise ValueError(f"Expected {minimum} to {maximum} characters.")
    return normalized


def normalize_canvas_title(value: str) -> str:
    return _text(value, 1, MAX_CANVAS_TITLE_LENGTH)


def normalize_canvas_summary(value: str) -> str:
    return _text(value, 0, MAX_CANVAS_SUMMARY_LENGTH)


def normalize_comment_body(value: str) -> str:
    return _text(value, 1, MAX_COMMENT_BODY_LENGTH)


def validate_tag_ids(value: list[UUID]) -> list[UUID]:
    if not isinstance(value, list) or len(value) > MAX_CANVAS_TAGS:
        raise ValueError(f"Expected at most {MAX_CANVAS_TAGS} tag IDs.")
    if any(not isinstance(item, UUID) for item in value):
        raise ValueError("Canvas tag IDs must be UUIDs.")
    if len(set(value)) != len(value):
        raise ValueError("Canvas tag IDs must be unique.")
    return value.copy()


def validate_comment_edit(body: str | None, status: str | None, reason: str | None) -> None:
    if body is not None and status is None and reason is None:
        return
    if (
        body is None
        and status in ("visible", "hidden")
        and isinstance(reason, str)
        and reason.strip()
    ):
        return
    raise ValueError("Change body, or moderate status with a reason.")
