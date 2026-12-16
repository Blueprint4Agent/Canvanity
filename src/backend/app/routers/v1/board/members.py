from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.board import (
    BoardAuditPageResponse,
    BoardAuditQuery,
    BoardMemberInviteForm,
    BoardMemberListResponse,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardMemberUpdateResponse,
)
from app.usecases.board.invite_member import Input as InviteMemberInput, InviteMember
from app.usecases.board.member_audit import Input as MemberAuditInput, MemberAudit
from app.usecases.board.members import Input as MembersInput, Members
from app.usecases.board.update_member import Input as UpdateMemberInput, UpdateMember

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
    return (await operation.execute(InviteMemberInput(user.id, board_id, form.to_domain()))).value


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
    return (await operation.execute(MembersInput(user.id, board_id, query.to_domain()))).value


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
        await operation.execute(UpdateMemberInput(user.id, board_id, user_id, form.to_domain()))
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
    return (await operation.execute(MemberAuditInput(user.id, board_id, query.to_domain()))).value
