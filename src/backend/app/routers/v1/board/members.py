from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_fields import MAX_BOARD_USER_ID
from app.common.domain.community.board_policy import (
    BoardJoinPolicy,
    BoardMediaSlot,
    BoardMemberRole,
    BoardMemberStatus,
    BoardVisibility,
)
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import (
    AuditReason,
    BoardRevision,
    BoardUserId,
    RequestModel,
    patch_schema,
)
from app.routers.common.responses import GradeSummary
from app.routers.common.types import LayoutModel, ShelfPolicyActions
from app.usecases.board.invite_member import Input as InviteMemberInput, InviteMember
from app.usecases.board.member_audit import Input as MemberAuditInput, MemberAudit
from app.usecases.board.members import Input as MembersInput, Members
from app.usecases.board.update_member import Input as UpdateMemberInput, UpdateMember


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


def _member_patch_schema(schema: dict) -> None:
    patch_schema(schema, ("role", "status", "grade_id"))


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


class BoardGradeAuditChange(BaseModel):
    before: list[GradeSummary]
    after: list[GradeSummary]
    replacement_grade_id: UUID | None = None
    reassigned_members: int = 0
    reassigned_board_policies: int = 0
    reassigned_shelf_policies: int = 0


class BoardMemberPatchForm(RequestModel):
    model_config = ConfigDict(json_schema_extra=_member_patch_schema)
    expected_revision: BoardRevision
    reason: AuditReason
    role: Literal["admin", "moderator", "member"] | SkipJsonSchema[None] = None
    status: Literal["active", "suspended", "banned"] | SkipJsonSchema[None] = None
    grade_id: UUID | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set & {"role", "status", "grade_id"}
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Provide at least one non-null member change.")
        return self


class BoardMemberInviteForm(RequestModel):
    user_id: BoardUserId
    expected_revision: BoardRevision
    reason: AuditReason


class _BoardQuery(RequestModel):
    model_config = ConfigDict(extra="ignore")


class BoardMembersQuery(_BoardQuery):
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, max_length=2048)
    q: str = Field(default="", max_length=200)
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None


class BoardAuditQuery(_BoardQuery):
    since: datetime
    until: datetime
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, max_length=2048)
    target_user_id: int | None = Field(default=None, gt=0, le=MAX_BOARD_USER_ID)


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


class BoardLayoutAuditChange(LayoutModel):
    before_revision: int
    after_revision: int
    before_hash: str
    after_hash: str
    widget_count: int


class BoardMediaAuditChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot: BoardMediaSlot
    before_asset_id: UUID | None
    after_asset_id: UUID | None
    before_revision: int
    after_revision: int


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


router = APIRouter()

MEMBER_READ_CODES = (
    BoardErrorCode.NOT_FOUND,
    BoardErrorCode.FORBIDDEN,
    BoardErrorCode.INVALID_CURSOR,
    BoardErrorCode.UNAVAILABLE,
)
MEMBER_READ_ERRORS = error_responses(*MEMBER_READ_CODES)
MEMBER_PATCH_ERRORS = error_responses(
    BoardErrorCode.NOT_FOUND,
    BoardErrorCode.FORBIDDEN,
    BoardErrorCode.MEMBER_NOT_FOUND,
    BoardErrorCode.INVALID_GRADE,
    BoardErrorCode.INVALID_MEMBER_CHANGE,
    BoardErrorCode.CONFLICT,
    BoardErrorCode.UNAVAILABLE,
)
MEMBER_AUDIT_ERRORS = error_responses(*MEMBER_READ_CODES, BoardErrorCode.INVALID_AUDIT_WINDOW)


@router.post(
    "/{board_id}/members",
    response_model=BoardMemberUpdateResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.INVITEE_NOT_FOUND,
        BoardErrorCode.INVITATION_CONFLICT,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def invite_member(
    board_id: UUID,
    form: BoardMemberInviteForm,
    response: Response,
    *,
    user: SessionUser,
    operation: InviteMember,
) -> BoardMemberUpdateResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            InviteMemberInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                target_user_id=form.user_id,
            )
        )
    ).value


@router.get(
    "/{board_id}/members", response_model=BoardMemberListResponse, responses=MEMBER_READ_ERRORS
)
@inject
async def members(
    board_id: UUID,
    response: Response,
    query: BoardMembersQuery = Depends(),
    *,
    user: SessionUser,
    operation: Members,
) -> BoardMemberListResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            MembersInput(
                user.id,
                board_id,
                limit=query.limit,
                cursor=query.cursor,
                q=query.q,
                role=query.role,
                status=query.status,
            )
        )
    ).value


@router.patch(
    "/{board_id}/members/{user_id}",
    response_model=BoardMemberUpdateResponse,
    responses=MEMBER_PATCH_ERRORS,
)
@inject
async def update_member(
    board_id: UUID,
    user_id: int,
    form: BoardMemberPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: UpdateMember,
) -> BoardMemberUpdateResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            UpdateMemberInput(
                user.id,
                board_id,
                user_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                role=form.role,
                status=form.status,
                grade_id=form.grade_id,
            )
        )
    ).value


@router.get(
    "/{board_id}/member-audit", response_model=BoardAuditPageResponse, responses=MEMBER_AUDIT_ERRORS
)
@inject
async def member_audit(
    board_id: UUID,
    response: Response,
    query: BoardAuditQuery = Depends(),
    *,
    user: SessionUser,
    operation: MemberAudit,
) -> BoardAuditPageResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            MemberAuditInput(
                user.id,
                board_id,
                since=query.since,
                until=query.until,
                limit=query.limit,
                cursor=query.cursor,
                target_user_id=query.target_user_id,
            )
        )
    ).value
