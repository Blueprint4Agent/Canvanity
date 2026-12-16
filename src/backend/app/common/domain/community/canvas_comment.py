from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

CommentStatus = Literal["visible", "hidden", "deleted"]


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentCreateForm:
    body: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentRevisionForm:
    expected_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentPatchForm(CommentRevisionForm):
    body: str | None = None
    status: Literal["visible", "hidden"] | None = None
    reason: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentQuery:
    status: Literal["visible", "all"] = "visible"
    limit: int = 20
    cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentCapabilities:
    edit: bool
    delete: bool
    moderate: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentResponse:
    id: UUID
    canvas_id: UUID
    author_id: int | None
    body: str | None
    status: CommentStatus
    revision: int
    created_at: datetime
    updated_at: datetime
    capabilities: CommentCapabilities


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentPage:
    items: list[CommentResponse]
    next_cursor: str | None = None
    can_create: bool
