from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from app.common.domain.community.canvas_fields import CommentStatus
from app.common.domain.community.values import MAX_CANVAS_REVISION
from app.modules.community.common.domain.values import AuditReason, Revision


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentCreateCommand:
    body: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentRevisionCommand:
    expected_revision: int

    def __post_init__(self) -> None:
        Revision(self.expected_revision, MAX_CANVAS_REVISION)


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentPatchCommand(CommentRevisionCommand):
    body: str | None = None
    status: Literal["visible", "hidden"] | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        CommentRevisionCommand.__post_init__(self)
        if self.reason is not None:
            object.__setattr__(self, "reason", AuditReason(self.reason).value)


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
class CommentResult:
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
    items: list[CommentResult]
    next_cursor: str | None = None
    can_create: bool


class CanvasCommentModule(Protocol):
    async def list(
        self, user_id: int | None, canvas_id: UUID, query: CommentQuery
    ) -> CommentPage: ...
    async def get(
        self, user_id: int | None, canvas_id: UUID, comment_id: UUID
    ) -> CommentResult: ...
    async def create(
        self, user_id: int, canvas_id: UUID, form: CommentCreateCommand
    ) -> CommentResult: ...
    async def change(
        self,
        user_id: int,
        canvas_id: UUID,
        comment_id: UUID,
        form: CommentPatchCommand | CommentRevisionCommand,
        *,
        delete: bool = False,
    ) -> CommentResult: ...
