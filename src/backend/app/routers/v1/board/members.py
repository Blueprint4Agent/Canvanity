from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import ConfigDict, Field, model_validator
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
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import (
    AuditReason,
    BoardRevision,
    BoardUserId,
    RequestModel,
    patch_schema,
)
from app.routers.common.responses import GradeSummary, ResponseModel
from app.routers.common.types import ShelfPolicyActions
from app.usecases.board.invite_member import Input as InviteMemberInput, InviteMember
from app.usecases.board.member_audit import Input as MemberAuditInput, MemberAudit
from app.usecases.board.members import Input as MembersInput, Members
from app.usecases.board.update_member import Input as UpdateMemberInput, UpdateMember


class BoardOwnershipMemberState(ResponseModel):
    user_id: int
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID


class BoardOwnershipState(ResponseModel):
    owner_id: int
    members: list[BoardOwnershipMemberState]


class BoardOwnershipAuditChange(ResponseModel):
    before: BoardOwnershipState
    after: BoardOwnershipState


class ShelfState(ResponseModel):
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


class ShelfAuditChange(ResponseModel):
    before: list[ShelfState]
    after: list[ShelfState]
    policies_before: ShelfPolicyActions | None = None
    policies_after: ShelfPolicyActions | None = None


class PolicyAuditChange(ResponseModel):
    shelf_id: UUID | None
    before: ShelfPolicyActions
    after: ShelfPolicyActions


class BoardSettingsState(ResponseModel):
    name: str
    description: str
    rules: str
    interest_ids: list[str]
    visibility: BoardVisibility
    join_policy: BoardJoinPolicy
    status: Literal["active", "archived", "suspended"]


class BoardSettingsAuditChange(ResponseModel):
    before: BoardSettingsState
    after: BoardSettingsState


class BoardGradeAuditChange(ResponseModel):
    before: list[GradeSummary]
    after: list[GradeSummary]
    replacement_grade_id: UUID | None = None
    reassigned_members: int = 0
    reassigned_board_policies: int = 0
    reassigned_shelf_policies: int = 0


class BoardMemberPatchForm(RequestModel):
    model_config = ConfigDict(
        json_schema_extra=lambda schema: patch_schema(schema, ("role", "status", "grade_id"))
    )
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


class BoardMemberPublic(ResponseModel):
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


class BoardMemberListResponse(ResponseModel):
    scope: Literal["management", "moderation"]
    items: list[BoardMemberDetail | BoardMemberPublic]
    next_cursor: str | None = None
    board_revision: int


class BoardMemberUpdateResponse(ResponseModel):
    member: BoardMemberDetail
    board_revision: int


class BoardAuditState(ResponseModel):
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None
    grade_id: UUID | None = None


class BoardLayoutAuditChange(ResponseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    before_revision: int
    after_revision: int
    before_hash: str
    after_hash: str
    widget_count: int


class BoardMediaAuditChange(ResponseModel):
    model_config = ConfigDict(extra="forbid")
    slot: BoardMediaSlot
    before_asset_id: UUID | None
    after_asset_id: UUID | None
    before_revision: int
    after_revision: int


class BoardMemberAuditResponse(ResponseModel):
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


class BoardAuditPageResponse(ResponseModel):
    items: list[BoardMemberAuditResponse]
    next_cursor: str | None = None
    board_revision: int


router = APIRouter(dependencies=[Depends(private_no_store)])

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
    *,
    user: SessionUser,
    operation: InviteMember,
) -> BoardMemberUpdateResponse:
    output = await operation.execute(
        InviteMemberInput(
            user.id,
            board_id,
            expected_revision=form.expected_revision,
            reason=form.reason,
            target_user_id=form.user_id,
        )
    )
    return BoardMemberUpdateResponse.model_validate(output.value)


@router.get(
    "/{board_id}/members", response_model=BoardMemberListResponse, responses=MEMBER_READ_ERRORS
)
@inject
async def members(
    board_id: UUID,
    query: BoardMembersQuery = Depends(),
    *,
    user: SessionUser,
    operation: Members,
) -> BoardMemberListResponse:
    output = await operation.execute(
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
    return BoardMemberListResponse.model_validate(output.value)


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
    *,
    user: SessionUser,
    operation: UpdateMember,
) -> BoardMemberUpdateResponse:
    output = await operation.execute(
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
    return BoardMemberUpdateResponse.model_validate(output.value)


@router.get(
    "/{board_id}/member-audit", response_model=BoardAuditPageResponse, responses=MEMBER_AUDIT_ERRORS
)
@inject
async def member_audit(
    board_id: UUID,
    query: BoardAuditQuery = Depends(),
    *,
    user: SessionUser,
    operation: MemberAudit,
) -> BoardAuditPageResponse:
    output = await operation.execute(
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
    return BoardAuditPageResponse.model_validate(output.value)
