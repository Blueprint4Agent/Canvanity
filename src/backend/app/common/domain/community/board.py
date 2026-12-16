from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from .board_audit import (
    BoardAuditState,
    BoardGradeAuditChange,
    BoardLayoutAuditChange,
    BoardMediaAuditChange,
    BoardOwnershipAuditChange,
    BoardSettingsAuditChange,
    PolicyAuditChange,
    ShelfAuditChange,
)
from .board_media import BoardMediaSummary
from .board_policy import (
    BoardAction,
    BoardJoinPolicy,
    BoardMemberRole,
    BoardMemberStatus,
    BoardPolicyActions,
    BoardVisibility,
    GradeSummary,
    ShelfPolicyActions,
)

MAX_BOARD_USER_ID = 2**31 - 1
MAX_BOARD_INTERESTS = 3
MAX_BOARD_GRADES = 20
MAX_BOARD_SHELVES = 100
BOARD_STAFF_ROLES = frozenset({"owner", "admin", "moderator"})
SHELF_FIELDS = ("name", "slug", "description", "icon", "purpose", "classification", "is_visible")
SHELF_AUDIT_ACTIONS = frozenset(
    {"shelf_created", "shelf_updated", "shelves_reordered", "shelf_deleted"}
)
BOARD_SETTING_FIELDS = (
    "name",
    "description",
    "rules",
    "interest_ids",
    "visibility",
    "join_policy",
    "status",
)
MAX_GRADE_RANK = 2**31 - 1
GRADE_AUDIT_ACTIONS = frozenset(
    {"grade_created", "grade_updated", "grades_reordered", "grade_deleted"}
)
ACTIONS: tuple[BoardAction, ...] = ("read_canvas", "create_canvas", "create_comment", "react")


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardSubscriptionResponse:
    subscribed: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardCreateForm:
    name: str
    slug: str
    description: str = ""
    interest_ids: list[str] = field(default_factory=list)
    visibility: BoardVisibility = "public"
    join_policy: BoardJoinPolicy = "open"


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardDeleteForm:
    expected_revision: int
    confirm_slug: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardOwnershipTransferForm:
    expected_revision: int
    target_user_id: int
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardOwnershipTransferResponse:
    board_id: UUID
    previous_owner_id: int
    owner_id: int
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardSummary:
    id: UUID
    owner_id: int
    slug: str
    name: str
    description: str
    visibility: BoardVisibility
    join_policy: BoardJoinPolicy
    status: Literal["active", "archived", "suspended"]
    revision: int
    interest_ids: list[str]
    created_at: datetime
    avatar_asset_id: UUID | None = None
    cover_asset_id: UUID | None = None
    avatar: BoardMediaSummary | None = None
    cover: BoardMediaSummary | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPageResponse:
    items: list[BoardSummary]
    next_cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class MembershipSummary:
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID
    grade_name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfSummary:
    id: UUID
    slug: str
    name: str
    description: str
    icon: str
    purpose: Literal["general", "notice"]
    classification: Literal["manual"]
    sort_order: int
    is_default: bool
    capabilities: dict[BoardAction, bool]


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfDetail(ShelfSummary):
    board_id: UUID
    is_visible: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfResponse:
    shelf: ShelfDetail
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelvesResponse:
    items: list[ShelfDetail]
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class PolicyChangeForm:
    expected_revision: int
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPoliciesForm(PolicyChangeForm):
    actions: BoardPolicyActions


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPoliciesForm(PolicyChangeForm):
    actions: ShelfPolicyActions


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPoliciesResponse:
    board_id: UUID
    actions: BoardPolicyActions
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPoliciesResponse:
    board_id: UUID
    shelf_id: UUID
    actions: ShelfPolicyActions
    effective_actions: BoardPolicyActions
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfCreateForm(PolicyChangeForm):
    name: str
    slug: str
    description: str = ""
    icon: str = "messages-square"
    purpose: Literal["general", "notice"] = "general"
    classification: Literal["manual"] = "manual"
    is_visible: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfOrderForm(PolicyChangeForm):
    shelf_ids: list[UUID]


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPatchForm(PolicyChangeForm):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    icon: str | None = None
    purpose: Literal["general", "notice"] | None = None
    classification: Literal["manual"] | None = None
    is_visible: bool | None = None

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(name for name in SHELF_FIELDS if getattr(self, name) is not None)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardSettingsPatchForm:
    expected_revision: int
    reason: str
    name: str | None = None
    description: str | None = None
    rules: str | None = None
    interest_ids: list[str] | None = None
    visibility: BoardVisibility | None = None
    join_policy: BoardJoinPolicy | None = None
    status: Literal["active", "archived"] | None = None

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(name for name in BOARD_SETTING_FIELDS if getattr(self, name) is not None)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardUpdateResponse:
    board: BoardSummary
    rules: str
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeChangeForm:
    expected_revision: int
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeCreateForm(BoardGradeChangeForm):
    name: str
    rank: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradePatchForm(BoardGradeChangeForm):
    name: str | None = None
    is_default: Literal[True] | None = None

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(name for name in ("name", "is_default") if getattr(self, name) is not None)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeOrderForm(BoardGradeChangeForm):
    grade_ids: list[UUID]


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeDeleteForm(BoardGradeChangeForm):
    replacement_grade_id: UUID


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradesResponse:
    items: list[GradeSummary]
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeResponse:
    grade: GradeSummary
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberPatchForm:
    expected_revision: int
    reason: str
    role: Literal["admin", "moderator", "member"] | None = None
    status: Literal["active", "suspended", "banned"] | None = None
    grade_id: UUID | None = None

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(
            name for name in ("role", "status", "grade_id") if getattr(self, name) is not None
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberInviteForm:
    user_id: int
    expected_revision: int
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMembersQuery:
    limit: int = 20
    cursor: str | None = None
    q: str = ""
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardAuditQuery:
    since: datetime
    until: datetime
    limit: int = 20
    cursor: str | None = None
    target_user_id: int | None = None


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
class BoardMemberListResponse:
    scope: Literal["management", "moderation"]
    items: list[BoardMemberDetail | BoardMemberPublic]
    next_cursor: str | None = None
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberUpdateResponse:
    member: BoardMemberDetail
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberAuditResponse:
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
class BoardAuditPageResponse:
    items: list[BoardMemberAuditResponse]
    next_cursor: str | None = None
    board_revision: int
