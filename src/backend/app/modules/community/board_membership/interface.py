from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from app.common.domain.community.board_fields import MAX_BOARD_USER_ID
from app.common.domain.community.board_policy import BoardMemberRole, BoardMemberStatus
from app.modules.community.common.domain.board_audit import (
    BoardAuditState,
    BoardGradeAuditChange,
    BoardLayoutAuditChange,
    BoardMediaAuditChange,
    BoardOwnershipAuditChange,
    BoardSettingsAuditChange,
    PolicyAuditChange,
    ShelfAuditChange,
)
from app.modules.community.common.domain.values import AuditedChange
from app.modules.community.common.interface import (
    BoardAuditQuery,
    BoardMemberPatchCommand,
    BoardMembersQuery,
    MembershipSummary,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberInviteCommand(AuditedChange):
    user_id: int

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if type(self.user_id) is not int or not 1 <= self.user_id <= MAX_BOARD_USER_ID:
            raise ValueError("Invalid user ID.")


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberPublic:
    user_id: int
    name: str
    handle: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberDetail(BoardMemberPublic):
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID
    grade_name: str
    grade_rank: int
    joined_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberListResult:
    scope: Literal["management", "moderation"]
    items: list[BoardMemberDetail | BoardMemberPublic]
    next_cursor: str | None = None
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberUpdateResult:
    member: BoardMemberDetail
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberAuditResult:
    id: UUID
    actor_user_id: int | None
    target_user_id: int | None
    action: str
    before: BoardAuditState | None = None
    after: BoardAuditState | None = None
    reason: str | None = None
    grade_change: BoardGradeAuditChange | None = None
    board_change: BoardSettingsAuditChange | None = None
    ownership_change: BoardOwnershipAuditChange | None = None
    shelf_change: ShelfAuditChange | None = None
    policy_change: PolicyAuditChange | None = None
    layout_change: BoardLayoutAuditChange | None = None
    media_change: BoardMediaAuditChange | None = None
    created_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardAuditPageResult:
    items: list[BoardMemberAuditResult]
    next_cursor: str | None = None
    board_revision: int


class BoardMembershipModule(Protocol):
    async def join(self, user_id: int, board_id: UUID) -> MembershipSummary: ...
    async def leave(self, user_id: int, board_id: UUID) -> None: ...
    async def invite(
        self, user_id: int, board_id: UUID, form: BoardMemberInviteCommand
    ) -> BoardMemberUpdateResult: ...
    async def members(
        self, user_id: int, board_id: UUID, query: BoardMembersQuery
    ) -> BoardMemberListResult: ...
    async def change_member(
        self, user_id: int, board_id: UUID, target_user_id: int, form: BoardMemberPatchCommand
    ) -> BoardMemberUpdateResult: ...
    async def member_audit(
        self, user_id: int, board_id: UUID, query: BoardAuditQuery
    ) -> BoardAuditPageResult: ...
