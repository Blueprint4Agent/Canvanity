from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.common.domain.community import board as domain, board_policy
from app.common.domain.community.board import (
    BOARD_SETTING_FIELDS,
    MAX_BOARD_GRADES,
    MAX_BOARD_INTERESTS,
    MAX_BOARD_SHELVES,
    MAX_BOARD_USER_ID,
    MAX_GRADE_RANK,
    SHELF_FIELDS,
)
from app.common.domain.community.board_policy import (
    BoardAction,
    BoardJoinPolicy,
    BoardMemberRole,
    BoardMemberStatus,
    BoardVisibility,
)
from app.routers.common.board_layout import BoardLayoutAuditChange
from app.routers.common.board_media import BoardMediaAuditChange, BoardMediaSummary


class BoardSubscriptionResponse(BaseModel):
    subscribed: bool


def _unique_interest_ids(value: list[str]) -> list[str]:
    if len(set(value)) != len(value) or any(not item or len(item) > 40 for item in value):
        raise ValueError("Select distinct official interests.")
    return value


class BoardCreateForm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    slug: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str = Field(default="", max_length=2000)
    interest_ids: list[str] = Field(default_factory=list, max_length=MAX_BOARD_INTERESTS)
    visibility: BoardVisibility = "public"
    join_policy: BoardJoinPolicy = "open"

    @field_validator("slug")
    @classmethod
    def reserved_slug(cls, value: str) -> str:
        if value in {"new", "settings", "admin", "by-slug"}:
            raise ValueError("Reserved board address.")
        return value

    @field_validator("interest_ids")
    @classmethod
    def unique_interests(cls, value: list[str]) -> list[str]:
        return _unique_interest_ids(value)

    @model_validator(mode="after")
    def private_join(self):
        if self.visibility == "private" and self.join_policy != "invite":
            raise ValueError("Private boards require invite membership.")
        return self

    def to_domain(self) -> domain.BoardCreateForm:
        return domain.BoardCreateForm(
            name=self.name,
            slug=self.slug,
            description=self.description,
            interest_ids=self.interest_ids,
            visibility=self.visibility,
            join_policy=self.join_policy,
        )


class BoardDeleteForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0)
    confirm_slug: str = Field(min_length=3, max_length=64)

    def to_domain(self) -> domain.BoardDeleteForm:
        return domain.BoardDeleteForm(
            expected_revision=self.expected_revision, confirm_slug=self.confirm_slug
        )


class BoardOwnershipTransferForm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_revision: int = Field(ge=0)
    target_user_id: int = Field(gt=0, le=MAX_BOARD_USER_ID, strict=True)
    reason: str = Field(min_length=1, max_length=500)

    def to_domain(self) -> domain.BoardOwnershipTransferForm:
        return domain.BoardOwnershipTransferForm(
            expected_revision=self.expected_revision,
            target_user_id=self.target_user_id,
            reason=self.reason,
        )


class BoardOwnershipTransferResponse(BaseModel):
    board_id: UUID
    previous_owner_id: int
    owner_id: int
    board_revision: int


class BoardOwnershipMemberState(BaseModel):
    user_id: int
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID


class BoardOwnershipState(BaseModel):
    owner_id: int
    members: list[BoardOwnershipMemberState]


class BoardOwnershipAuditChange(BaseModel):
    before: BoardOwnershipState
    after: BoardOwnershipState


class BoardSummary(BaseModel):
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


class BoardPageResponse(BaseModel):
    items: list[BoardSummary]
    next_cursor: str | None = None


class GradeSummary(BaseModel):
    id: UUID
    name: str
    rank: int
    is_default: bool


class MembershipSummary(BaseModel):
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID
    grade_name: str


class ShelfSummary(BaseModel):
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


class ShelfDetail(ShelfSummary):
    board_id: UUID
    is_visible: bool


class ShelfResponse(BaseModel):
    shelf: ShelfDetail
    board_revision: int


class ShelvesResponse(BaseModel):
    items: list[ShelfDetail]
    board_revision: int


class ActionPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    audience: Literal["public", "members"]
    min_grade_id: UUID | None = None
    staff_only: bool = Field(default=False, strict=True)
    staff_bypass: bool = Field(default=True, strict=True)

    @model_validator(mode="after")
    def valid_shape(self):
        if self.audience == "public":
            valid = self.min_grade_id is None and not self.staff_only
        else:
            valid = (self.min_grade_id is None) == self.staff_only
        if not valid:
            raise ValueError("Use public reading, a minimum member grade, or staff-only access.")
        return self

    def to_domain(self) -> board_policy.ActionPolicy:
        return board_policy.ActionPolicy(
            audience=self.audience,
            min_grade_id=self.min_grade_id,
            staff_only=self.staff_only,
            staff_bypass=self.staff_bypass,
        )


class BoardPolicyActions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    read_canvas: ActionPolicy
    create_canvas: ActionPolicy
    create_comment: ActionPolicy
    react: ActionPolicy

    @model_validator(mode="after")
    def public_read_only(self):
        for action in ("create_canvas", "create_comment", "react"):
            value = getattr(self, action)
            if value is not None and value.audience == "public":
                raise ValueError("Only read_canvas may allow public access.")
        return self

    def to_domain(self) -> board_policy.BoardPolicyActions:
        return board_policy.BoardPolicyActions(
            read_canvas=self.read_canvas.to_domain(),
            create_canvas=self.create_canvas.to_domain(),
            create_comment=self.create_comment.to_domain(),
            react=self.react.to_domain(),
        )


class ShelfPolicyActions(BoardPolicyActions):
    read_canvas: ActionPolicy | None
    create_canvas: ActionPolicy | None
    create_comment: ActionPolicy | None
    react: ActionPolicy | None

    def to_domain(self) -> board_policy.ShelfPolicyActions:
        return board_policy.ShelfPolicyActions(
            read_canvas=self.read_canvas.to_domain() if self.read_canvas is not None else None,
            create_canvas=self.create_canvas.to_domain()
            if self.create_canvas is not None
            else None,
            create_comment=self.create_comment.to_domain()
            if self.create_comment is not None
            else None,
            react=self.react.to_domain() if self.react is not None else None,
        )


class PolicyChangeForm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)

    def to_domain(self) -> domain.PolicyChangeForm:
        return domain.PolicyChangeForm(expected_revision=self.expected_revision, reason=self.reason)


class BoardPoliciesForm(PolicyChangeForm):
    actions: BoardPolicyActions

    def to_domain(self) -> domain.BoardPoliciesForm:
        return domain.BoardPoliciesForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            actions=self.actions.to_domain(),
        )


class ShelfPoliciesForm(PolicyChangeForm):
    actions: ShelfPolicyActions

    def to_domain(self) -> domain.ShelfPoliciesForm:
        return domain.ShelfPoliciesForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            actions=self.actions.to_domain(),
        )


class BoardPoliciesResponse(BaseModel):
    board_id: UUID
    actions: BoardPolicyActions
    board_revision: int


class ShelfPoliciesResponse(BaseModel):
    board_id: UUID
    shelf_id: UUID
    actions: ShelfPolicyActions
    effective_actions: BoardPolicyActions
    board_revision: int


class ShelfCreateForm(PolicyChangeForm):
    name: str = Field(min_length=1, max_length=80)
    slug: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str = Field(default="", max_length=2000)
    icon: str = Field(default="messages-square", min_length=1, max_length=40)
    purpose: Literal["general", "notice"] = "general"
    classification: Literal["manual"] = "manual"
    is_visible: bool = Field(default=True, strict=True)

    def to_domain(self) -> domain.ShelfCreateForm:
        return domain.ShelfCreateForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            name=self.name,
            slug=self.slug,
            description=self.description,
            icon=self.icon,
            purpose=self.purpose,
            classification=self.classification,
            is_visible=self.is_visible,
        )


class ShelfOrderForm(PolicyChangeForm):
    shelf_ids: list[UUID] = Field(min_length=1, max_length=MAX_BOARD_SHELVES)

    @field_validator("shelf_ids")
    @classmethod
    def unique_shelves(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Provide each shelf exactly once.")
        return value

    def to_domain(self) -> domain.ShelfOrderForm:
        return domain.ShelfOrderForm(
            expected_revision=self.expected_revision, reason=self.reason, shelf_ids=self.shelf_ids
        )


class ShelfState(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    description: str
    icon: str
    purpose: Literal["general", "notice"]
    classification: Literal["manual"]
    is_visible: bool
    is_default: bool
    sort_order: int


class ShelfAuditChange(BaseModel):
    before: list[ShelfState]
    after: list[ShelfState]
    policies_before: ShelfPolicyActions | None = None
    policies_after: ShelfPolicyActions | None = None


class PolicyAuditChange(BaseModel):
    shelf_id: UUID | None
    before: ShelfPolicyActions
    after: ShelfPolicyActions


def _patch_schema(schema: dict, changes: tuple[str, ...]) -> None:
    # Omission preserves a field; explicit null is invalid in the request contract.
    for field in changes:
        schema["properties"][field].pop("default", None)
    schema["allOf"] = [
        {
            "anyOf": [
                {
                    "type": "object",
                    "properties": {field: schema["properties"][field]},
                    "required": [field],
                }
                for field in changes
            ]
        }
    ]


def _member_patch_schema(schema: dict) -> None:
    _patch_schema(schema, ("role", "status", "grade_id"))


def _grade_patch_schema(schema: dict) -> None:
    _patch_schema(schema, ("name", "is_default"))


def _board_patch_schema(schema: dict) -> None:
    _patch_schema(schema, BOARD_SETTING_FIELDS)


def _shelf_patch_schema(schema: dict) -> None:
    _patch_schema(schema, SHELF_FIELDS)


class ShelfPatchForm(PolicyChangeForm):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, json_schema_extra=_shelf_patch_schema
    )
    name: str = Field(default=None, min_length=1, max_length=80)
    slug: str = Field(
        default=None, min_length=3, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    description: str = Field(default=None, max_length=2000)
    icon: str = Field(default=None, min_length=1, max_length=40)
    purpose: Literal["general", "notice"] = None
    classification: Literal["manual"] = None
    is_visible: bool = Field(default=None, strict=True)

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set.intersection(SHELF_FIELDS):
            raise ValueError("Provide at least one shelf field to change.")
        return self

    def to_domain(self) -> domain.ShelfPatchForm:
        return domain.ShelfPatchForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            name=self.name,
            slug=self.slug,
            description=self.description,
            icon=self.icon,
            purpose=self.purpose,
            classification=self.classification,
            is_visible=self.is_visible,
        )


class BoardSettingsPatchForm(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, json_schema_extra=_board_patch_schema
    )
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)
    name: Annotated[str, Field(min_length=1, max_length=80)] | SkipJsonSchema[None] = None
    description: Annotated[str, Field(max_length=2000)] | SkipJsonSchema[None] = None
    rules: Annotated[str, Field(max_length=10000)] | SkipJsonSchema[None] = None
    interest_ids: (
        Annotated[list[str], Field(max_length=MAX_BOARD_INTERESTS)] | SkipJsonSchema[None]
    ) = None
    visibility: BoardVisibility | SkipJsonSchema[None] = None
    join_policy: BoardJoinPolicy | SkipJsonSchema[None] = None
    status: Literal["active", "archived"] | SkipJsonSchema[None] = None

    @field_validator("interest_ids")
    @classmethod
    def unique_interests(cls, value: list[str] | None) -> list[str] | None:
        return _unique_interest_ids(value) if value is not None else None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set & set(BOARD_SETTING_FIELDS)
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Provide at least one non-null board setting.")
        return self

    def to_domain(self) -> domain.BoardSettingsPatchForm:
        return domain.BoardSettingsPatchForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            name=self.name,
            description=self.description,
            rules=self.rules,
            interest_ids=self.interest_ids,
            visibility=self.visibility,
            join_policy=self.join_policy,
            status=self.status,
        )


class BoardSettingsState(BaseModel):
    name: str
    description: str
    rules: str
    interest_ids: list[str]
    visibility: BoardVisibility
    join_policy: BoardJoinPolicy
    status: Literal["active", "archived", "suspended"]


class BoardSettingsAuditChange(BaseModel):
    before: BoardSettingsState
    after: BoardSettingsState


class BoardUpdateResponse(BaseModel):
    board: BoardSummary
    rules: str
    board_revision: int


class BoardGradeChangeForm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)


class BoardGradeCreateForm(BoardGradeChangeForm):
    name: str = Field(min_length=1, max_length=30)
    rank: int = Field(ge=0, le=MAX_GRADE_RANK, strict=True)

    def to_domain(self) -> domain.BoardGradeCreateForm:
        return domain.BoardGradeCreateForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            name=self.name,
            rank=self.rank,
        )


class BoardGradePatchForm(BoardGradeChangeForm):
    model_config = ConfigDict(json_schema_extra=_grade_patch_schema)
    name: Annotated[str, Field(min_length=1, max_length=30)] | SkipJsonSchema[None] = None
    is_default: Literal[True] | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set & {"name", "is_default"}
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Provide a name or select this grade as the default.")
        return self

    def to_domain(self) -> domain.BoardGradePatchForm:
        return domain.BoardGradePatchForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            name=self.name,
            is_default=self.is_default,
        )


class BoardGradeOrderForm(BoardGradeChangeForm):
    grade_ids: list[UUID] = Field(min_length=1, max_length=MAX_BOARD_GRADES)

    @field_validator("grade_ids")
    @classmethod
    def unique_grades(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("Grade IDs must be unique.")
        return value

    def to_domain(self) -> domain.BoardGradeOrderForm:
        return domain.BoardGradeOrderForm(
            expected_revision=self.expected_revision, reason=self.reason, grade_ids=self.grade_ids
        )


class BoardGradeDeleteForm(BoardGradeChangeForm):
    replacement_grade_id: UUID

    def to_domain(self) -> domain.BoardGradeDeleteForm:
        return domain.BoardGradeDeleteForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            replacement_grade_id=self.replacement_grade_id,
        )


class BoardGradesResponse(BaseModel):
    items: list[GradeSummary]
    board_revision: int


class BoardGradeResponse(BaseModel):
    grade: GradeSummary
    board_revision: int


class BoardGradeAuditChange(BaseModel):
    before: list[GradeSummary]
    after: list[GradeSummary]
    replacement_grade_id: UUID | None = None
    reassigned_members: int = 0
    reassigned_board_policies: int = 0
    reassigned_shelf_policies: int = 0


class BoardMemberPatchForm(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, json_schema_extra=_member_patch_schema
    )
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)
    role: Literal["admin", "moderator", "member"] | SkipJsonSchema[None] = None
    status: Literal["active", "suspended", "banned"] | SkipJsonSchema[None] = None
    grade_id: UUID | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set & {"role", "status", "grade_id"}
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Provide at least one non-null member change.")
        return self

    def to_domain(self) -> domain.BoardMemberPatchForm:
        return domain.BoardMemberPatchForm(
            expected_revision=self.expected_revision,
            reason=self.reason,
            role=self.role,
            status=self.status,
            grade_id=self.grade_id,
        )


class BoardMemberInviteForm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    user_id: int = Field(gt=0, le=MAX_BOARD_USER_ID, strict=True)
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)

    def to_domain(self) -> domain.BoardMemberInviteForm:
        return domain.BoardMemberInviteForm(
            user_id=self.user_id, expected_revision=self.expected_revision, reason=self.reason
        )


class BoardMembersQuery(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, max_length=2048)
    q: str = Field(default="", max_length=200)
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None

    def to_domain(self) -> domain.BoardMembersQuery:
        return domain.BoardMembersQuery(
            limit=self.limit, cursor=self.cursor, q=self.q, role=self.role, status=self.status
        )


class BoardAuditQuery(BaseModel):
    since: datetime
    until: datetime
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, max_length=2048)
    target_user_id: int | None = Field(default=None, gt=0, le=MAX_BOARD_USER_ID)

    def to_domain(self) -> domain.BoardAuditQuery:
        return domain.BoardAuditQuery(
            since=self.since,
            until=self.until,
            limit=self.limit,
            cursor=self.cursor,
            target_user_id=self.target_user_id,
        )


class BoardMemberPublic(BaseModel):
    user_id: int
    name: str
    handle: str | None


class BoardMemberDetail(BoardMemberPublic):
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID
    grade_name: str
    grade_rank: int
    joined_at: datetime


class BoardMemberListResponse(BaseModel):
    scope: Literal["management", "moderation"]
    items: list[BoardMemberDetail | BoardMemberPublic]
    next_cursor: str | None = None
    board_revision: int


class BoardMemberUpdateResponse(BaseModel):
    member: BoardMemberDetail
    board_revision: int


class BoardAuditState(BaseModel):
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None
    grade_id: UUID | None = None


class BoardMemberAuditResponse(BaseModel):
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


class BoardAuditPageResponse(BaseModel):
    items: list[BoardMemberAuditResponse]
    next_cursor: str | None = None
    board_revision: int
