from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

from app.common.domain.community.board_fields import (
    BOARD_SETTING_FIELDS,
    MAX_BOARD_GRADES,
    MAX_BOARD_SHELVES,
    MAX_DESCRIPTION_LENGTH,
    MAX_GRADE_RANK,
    MAX_RULES_LENGTH,
    MAX_SHELF_ICON_LENGTH,
    SHELF_FIELDS,
    normalize_name,
    normalize_text,
)
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_policy import (
    BoardAction,
    BoardJoinPolicy,
    BoardMediaSlot,
    BoardMemberRole,
    BoardMemberStatus,
    BoardPolicyActions,
    BoardVisibility,
    ShelfPolicyActions,
)
from app.common.domain.community.canvas_document import CanvasContent
from app.common.domain.community.canvas_fields import CanvasStatus, CanvasVisibility
from app.common.domain.community.values import MAX_CANVAS_REVISION, MAX_INT32
from app.modules.community.common.domain.values import AuditedChange, AuditReason, Revision


@dataclass(frozen=True, slots=True)
class TagResult:
    id: UUID
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class GradeSummary:
    id: UUID
    name: str
    rank: int
    is_default: bool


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
class BoardMediaUpdateResult:
    board_id: UUID
    slot: BoardMediaSlot
    media: BoardMediaSummary | None
    board_revision: int
    changed: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardCreateCommand:
    name: str
    slug: str
    description: str = ""
    interest_ids: list[str] = field(default_factory=list)
    visibility: BoardVisibility = "public"
    join_policy: BoardJoinPolicy = "open"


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
class PolicyChangeCommand(AuditedChange):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPoliciesCommand(PolicyChangeCommand):
    actions: BoardPolicyActions


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPoliciesCommand(PolicyChangeCommand):
    actions: ShelfPolicyActions


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfCreateCommand(PolicyChangeCommand):
    name: str
    slug: str
    description: str = ""
    icon: str = "messages-square"
    purpose: Literal["general", "notice"] = "general"
    classification: Literal["manual"] = "manual"
    is_visible: bool = True

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        _validate_shelf_settings(self)


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfOrderCommand(PolicyChangeCommand):
    shelf_ids: list[UUID]

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if not 1 <= len(self.shelf_ids) <= MAX_BOARD_SHELVES or len(set(self.shelf_ids)) != len(
            self.shelf_ids
        ):
            raise ValueError("Expected distinct IDs.")


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPatchCommand(PolicyChangeCommand):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    icon: str | None = None
    purpose: Literal["general", "notice"] | None = None
    classification: Literal["manual"] | None = None
    is_visible: bool | None = None

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if not self.fields_set:
            raise ValueError("Provide at least one shelf field.")
        _validate_shelf_settings(self)

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(name for name in SHELF_FIELDS if getattr(self, name) is not None)


def _validate_shelf_settings(command: ShelfCreateCommand | ShelfPatchCommand) -> None:
    if command.description is not None:
        object.__setattr__(
            command, "description", normalize_text(command.description, MAX_DESCRIPTION_LENGTH)
        )
    if command.icon is not None:
        object.__setattr__(command, "icon", normalize_name(command.icon, MAX_SHELF_ICON_LENGTH))
    if (
        command.purpose not in (None, "general", "notice")
        or command.classification not in (None, "manual")
        or (command.is_visible is not None and type(command.is_visible) is not bool)
    ):
        raise ValueError("Invalid shelf setting.")


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardSettingsPatchCommand(AuditedChange):
    name: str | None = None
    description: str | None = None
    rules: str | None = None
    interest_ids: list[str] | None = None
    visibility: BoardVisibility | None = None
    join_policy: BoardJoinPolicy | None = None
    status: Literal["active", "archived"] | None = None

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if not self.fields_set:
            raise ValueError("Provide at least one board setting.")
        if (
            self.status not in (None, "active", "archived")
            or self.visibility not in (None, "public", "private")
            or self.join_policy not in (None, "open", "invite")
        ):
            raise ValueError("Invalid board setting.")
        if self.description is not None:
            object.__setattr__(
                self, "description", normalize_text(self.description, MAX_DESCRIPTION_LENGTH)
            )
        if self.rules is not None:
            object.__setattr__(self, "rules", normalize_text(self.rules, MAX_RULES_LENGTH))

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(name for name in BOARD_SETTING_FIELDS if getattr(self, name) is not None)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeCreateCommand(AuditedChange):
    name: str
    rank: int

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if type(self.rank) is not int or not 0 <= self.rank <= MAX_GRADE_RANK:
            raise ValueError("Invalid grade rank.")


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradePatchCommand(AuditedChange):
    name: str | None = None
    is_default: Literal[True] | None = None

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if not self.fields_set or (self.is_default is not None and self.is_default is not True):
            raise ValueError("Provide a name or select this grade as the default.")

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(name for name in ("name", "is_default") if getattr(self, name) is not None)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeOrderCommand(AuditedChange):
    grade_ids: list[UUID]

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if not 1 <= len(self.grade_ids) <= MAX_BOARD_GRADES or len(set(self.grade_ids)) != len(
            self.grade_ids
        ):
            raise ValueError("Expected distinct IDs.")


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeDeleteCommand(AuditedChange):
    replacement_grade_id: UUID


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMemberPatchCommand(AuditedChange):
    role: Literal["admin", "moderator", "member"] | None = None
    status: Literal["active", "suspended", "banned"] | None = None
    grade_id: UUID | None = None

    def __post_init__(self) -> None:
        AuditedChange.__post_init__(self)
        if (
            not self.fields_set
            or self.role not in (None, "moderator", "member", "admin")
            or self.status not in (None, "active", "banned", "suspended")
        ):
            raise ValueError("Invalid member change.")

    @property
    def fields_set(self) -> frozenset[str]:
        return frozenset(
            name for name in ("role", "status", "grade_id") if getattr(self, name) is not None
        )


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
class BoardLayoutSaveCommand:
    expected_revision: int
    document: BoardLayoutDocument
    reason: str

    def __post_init__(self) -> None:
        Revision(self.expected_revision, MAX_INT32)
        object.__setattr__(self, "reason", AuditReason(self.reason).value)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasLikeResult:
    count: int
    liked: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasCreateCommand:
    tag_ids: list[UUID] = field(default_factory=list)
    shelf_id: UUID
    title: str
    summary: str = ""
    visibility: CanvasVisibility = "members"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasRevisionCommand:
    expected_revision: int

    def __post_init__(self) -> None:
        Revision(self.expected_revision, MAX_CANVAS_REVISION)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasDocumentSaveCommand(CanvasRevisionCommand):
    document: CanvasContent


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasUnpublishCommand:
    expected_publication_revision: int

    def __post_init__(self) -> None:
        Revision(self.expected_publication_revision, MAX_CANVAS_REVISION)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublishCommand(CanvasUnpublishCommand):
    expected_metadata_revision: int
    expected_document_revision: int

    def __post_init__(self) -> None:
        CanvasUnpublishCommand.__post_init__(self)
        Revision(self.expected_metadata_revision, MAX_CANVAS_REVISION)
        Revision(self.expected_document_revision, MAX_CANVAS_REVISION)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPatchCommand(CanvasRevisionCommand):
    title: str | None = None
    summary: str | None = None
    shelf_id: UUID | None = None
    visibility: CanvasVisibility | None = None
    tag_ids: list[UUID] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasMetadata:
    id: UUID
    board_id: UUID
    shelf_id: UUID
    author_id: int | None
    title: str
    summary: str
    visibility: CanvasVisibility
    status: CanvasStatus
    revision: int
    trashed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    tags: list[TagResult] = field(default_factory=list)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasCapabilities:
    read_document: bool
    edit_metadata: bool
    edit_document: bool
    trash: bool
    restore: bool
    publish: bool = False
    unpublish: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationInfo:
    publication_revision: int
    source_metadata_revision: int
    source_document_revision: int
    published_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasResult:
    canvas: CanvasMetadata
    document_revision: int
    view: Literal["draft"] = "draft"
    capabilities: CanvasCapabilities
    publication_revision: int = 0
    publication: CanvasPublicationInfo | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationMetadata:
    id: UUID
    board_id: UUID
    shelf_id: UUID
    author_id: int | None
    title: str
    summary: str
    visibility: CanvasVisibility
    status: Literal["published"] = "published"
    tags: list[TagResult]


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedQuery:
    limit: int = 20
    sort: Literal["latest"] = "latest"
    interest_id: str | None = None
    tag_id: UUID | None = None
    cursor: str | None = None
    board_id: UUID | None = None
    shelf_id: UUID | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedLocation:
    id: UUID
    slug: str
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedItem(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    board: CanvasFeedLocation
    shelf: CanvasFeedLocation
    view: Literal["publication"] = "publication"
