from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.common.community.board import (
    BoardAuditPageResponse,
    BoardAuditQuery,
    BoardCreateForm,
    BoardDeleteForm,
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardGradeResponse,
    BoardGradesResponse,
    BoardMemberInviteForm,
    BoardMemberListResponse,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardMemberUpdateResponse,
    BoardOwnershipTransferForm,
    BoardOwnershipTransferResponse,
    BoardPageResponse,
    BoardSettingsPatchForm,
    BoardSubscriptionResponse,
    BoardSummary,
    BoardUpdateResponse,
    MembershipSummary,
)
from app.common.community.board_home import BoardHomeResponse
from app.common.community.board_layout import BoardLayoutResponse, BoardLayoutSaveForm
from app.common.community.errors import BoardErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.uploads import BoardLayoutRoute
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.board.change_grade import ChangeGrade, Input as ChangeGradeInput
from app.usecases.board.create_board import CreateBoard, Input as CreateBoardInput
from app.usecases.board.create_grade import CreateGrade, Input as CreateGradeInput
from app.usecases.board.delete_empty_board import DeleteEmptyBoard, Input as DeleteEmptyBoardInput
from app.usecases.board.delete_grade import DeleteGrade, Input as DeleteGradeInput
from app.usecases.board.get_board_home import GetBoardHome, Input as GetBoardHomeInput
from app.usecases.board.get_board_subscription import (
    GetBoardSubscription,
    Input as GetBoardSubscriptionInput,
)
from app.usecases.board.get_layout import GetLayout, Input as GetLayoutInput
from app.usecases.board.grades import Grades, Input as GradesInput
from app.usecases.board.invite_member import Input as InviteMemberInput, InviteMember
from app.usecases.board.join_board import Input as JoinBoardInput, JoinBoard
from app.usecases.board.leave_board import Input as LeaveBoardInput, LeaveBoard
from app.usecases.board.list_boards import Input as ListBoardsInput, ListBoards
from app.usecases.board.member_audit import Input as MemberAuditInput, MemberAudit
from app.usecases.board.members import Input as MembersInput, Members
from app.usecases.board.reorder_grades import Input as ReorderGradesInput, ReorderGrades
from app.usecases.board.save_layout import Input as SaveLayoutInput, SaveLayout
from app.usecases.board.set_board_subscription import (
    Input as SetBoardSubscriptionInput,
    SetBoardSubscription,
)
from app.usecases.board.transfer_board_ownership import (
    Input as TransferBoardOwnershipInput,
    TransferBoardOwnership,
)
from app.usecases.board.update_board import Input as UpdateBoardInput, UpdateBoard
from app.usecases.board.update_member import Input as UpdateMemberInput, UpdateMember

router = APIRouter()
layout_router = APIRouter(route_class=BoardLayoutRoute)
READ_ERRORS = error_responses(BoardErrorCode.NOT_FOUND, BoardErrorCode.UNAVAILABLE)


@router.get(
    "/{board_id}/subscription", response_model=BoardSubscriptionResponse, responses=READ_ERRORS
)
@inject
async def get_board_subscription(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: GetBoardSubscription,
) -> BoardSubscriptionResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetBoardSubscriptionInput(user.id, board_id))).value


@router.put(
    "/{board_id}/subscription",
    response_model=BoardSubscriptionResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE
    ),
)
@inject
async def subscribe_board(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: SetBoardSubscription,
) -> BoardSubscriptionResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(SetBoardSubscriptionInput(user.id, board_id, subscribed=True))
    ).value


@router.delete(
    "/{board_id}/subscription", response_model=BoardSubscriptionResponse, responses=READ_ERRORS
)
@inject
async def unsubscribe_board(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: SetBoardSubscription,
) -> BoardSubscriptionResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(SetBoardSubscriptionInput(user.id, board_id, subscribed=False))
    ).value


@router.get(
    "",
    openapi_extra={"security": [{}]},
    response_model=BoardPageResponse,
    responses=error_responses(BoardErrorCode.INVALID_CURSOR),
)
@inject
async def list_boards(
    response: Response,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=2048),
    q: str = Query(default="", max_length=200),
    interest_id: str | None = Query(default=None, max_length=40),
    mine: bool = False,
    *,
    user: OptionalTokenUser,
    operation: ListBoards,
) -> BoardPageResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListBoardsInput(
                user.id if user else None,
                limit=limit,
                cursor=cursor,
                q=q.strip(),
                interest_id=interest_id,
                mine=mine,
            )
        )
    ).value


@router.post(
    "",
    response_model=BoardSummary,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        BoardErrorCode.SLUG_TAKEN,
        BoardErrorCode.LIMIT_REACHED,
        BoardErrorCode.INVALID_INTEREST,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def create_board(
    form: BoardCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateBoard,
) -> BoardSummary:
    board = (await operation.execute(CreateBoardInput(user.id, form))).value
    response.headers["Location"] = f"/api/v1/boards/{board.id}"
    response.headers["Cache-Control"] = "private, no-store"
    return board


@router.get(
    "/by-slug/{slug}",
    openapi_extra={"security": [{}]},
    response_model=BoardHomeResponse,
    responses=READ_ERRORS,
)
@inject
async def home_by_slug(
    slug: str,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetBoardHome,
) -> BoardHomeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetBoardHomeInput(user.id if user else None, slug=slug))).value


@router.get(
    "/{board_id}",
    openapi_extra={"security": [{}]},
    response_model=BoardHomeResponse,
    responses=READ_ERRORS,
)
@router.get(
    "/{board_id}/home",
    openapi_extra={"security": [{}]},
    response_model=BoardHomeResponse,
    responses=READ_ERRORS,
)
@inject
async def board_home(
    board_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetBoardHome,
) -> BoardHomeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(GetBoardHomeInput(user.id if user else None, board_id=board_id))
    ).value


@router.patch(
    "/{board_id}",
    response_model=BoardUpdateResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.INVALID_INTEREST,
        BoardErrorCode.INVALID_SETTINGS,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def update_board(
    board_id: UUID,
    form: BoardSettingsPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: UpdateBoard,
) -> BoardUpdateResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(UpdateBoardInput(user.id, board_id, form))).value


@router.delete(
    "/{board_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.DELETE_CONFIRMATION,
        BoardErrorCode.NOT_EMPTY,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def delete_empty_board(
    board_id: UUID,
    form: BoardDeleteForm,
    *,
    user: SessionUser,
    operation: DeleteEmptyBoard,
) -> None:
    await operation.execute(DeleteEmptyBoardInput(user.id, board_id, form))


@router.post(
    "/{board_id}/ownership-transfer",
    response_model=BoardOwnershipTransferResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.CONFLICT,
        BoardErrorCode.INVALID_OWNERSHIP_TARGET,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def transfer_board_ownership(
    board_id: UUID,
    form: BoardOwnershipTransferForm,
    response: Response,
    *,
    user: SessionUser,
    operation: TransferBoardOwnership,
) -> BoardOwnershipTransferResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(TransferBoardOwnershipInput(user.id, board_id, form))).value


MEMBERSHIP_ERRORS = error_responses(
    BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE
)


@router.post("/{board_id}/join", response_model=MembershipSummary, responses=MEMBERSHIP_ERRORS)
@inject
async def join_board(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: JoinBoard,
) -> MembershipSummary:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(JoinBoardInput(user.id, board_id))).value


@router.delete(
    "/{board_id}/membership",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.OWNER_CANNOT_LEAVE,
        BoardErrorCode.UNAVAILABLE,
    ),
)
@inject
async def leave_board(board_id: UUID, *, user: SessionUser, operation: LeaveBoard) -> None:
    await operation.execute(LeaveBoardInput(user.id, board_id))


GRADE_WRITE_CODES = (
    BoardErrorCode.NOT_FOUND,
    BoardErrorCode.FORBIDDEN,
    BoardErrorCode.CONFLICT,
    BoardErrorCode.UNAVAILABLE,
)


@router.get(
    "/{board_id}/grades",
    openapi_extra={"security": [{}]},
    response_model=BoardGradesResponse,
    responses=READ_ERRORS,
)
@inject
async def grades(
    board_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: Grades,
) -> BoardGradesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GradesInput(user.id if user else None, board_id))).value


@router.post(
    "/{board_id}/grades",
    status_code=status.HTTP_201_CREATED,
    response_model=BoardGradeResponse,
    responses=error_responses(
        *GRADE_WRITE_CODES,
        BoardErrorCode.GRADE_LIMIT_REACHED,
        BoardErrorCode.GRADE_NAME_TAKEN,
        BoardErrorCode.GRADE_RANK_TAKEN,
    ),
)
@inject
async def create_grade(
    board_id: UUID,
    form: BoardGradeCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateGrade,
) -> BoardGradeResponse:
    result = (await operation.execute(CreateGradeInput(user.id, board_id, form))).value
    response.headers["Location"] = f"/api/v1/boards/{board_id}/grades/{result.grade.id}"
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.patch(
    "/{board_id}/grades/order",
    response_model=BoardGradesResponse,
    responses=error_responses(*GRADE_WRITE_CODES, BoardErrorCode.INVALID_GRADE_ORDER),
)
@inject
async def reorder_grades(
    board_id: UUID,
    form: BoardGradeOrderForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ReorderGrades,
) -> BoardGradesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ReorderGradesInput(user.id, board_id, form))).value


@router.patch(
    "/{board_id}/grades/{grade_id}",
    response_model=BoardGradeResponse,
    responses=error_responses(
        *GRADE_WRITE_CODES, BoardErrorCode.GRADE_NOT_FOUND, BoardErrorCode.GRADE_NAME_TAKEN
    ),
)
@inject
async def change_grade(
    board_id: UUID,
    grade_id: UUID,
    form: BoardGradePatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeGrade,
) -> BoardGradeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ChangeGradeInput(user.id, board_id, grade_id, form))).value


@router.delete(
    "/{board_id}/grades/{grade_id}",
    response_model=BoardGradesResponse,
    responses=error_responses(
        *GRADE_WRITE_CODES,
        BoardErrorCode.GRADE_NOT_FOUND,
        BoardErrorCode.INVALID_GRADE,
        BoardErrorCode.LAST_GRADE,
    ),
)
@inject
async def delete_grade(
    board_id: UUID,
    grade_id: UUID,
    form: BoardGradeDeleteForm,
    response: Response,
    *,
    user: SessionUser,
    operation: DeleteGrade,
) -> BoardGradesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(DeleteGradeInput(user.id, board_id, grade_id, form))).value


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
    return (await operation.execute(InviteMemberInput(user.id, board_id, form))).value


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
    return (await operation.execute(MembersInput(user.id, board_id, query))).value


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
    return (await operation.execute(UpdateMemberInput(user.id, board_id, user_id, form))).value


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
    return (await operation.execute(MemberAuditInput(user.id, board_id, query))).value


LAYOUT_ERRORS = error_responses(
    BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE
)


@router.get("/{board_id}/layout", response_model=BoardLayoutResponse, responses=LAYOUT_ERRORS)
@inject
async def get_layout(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: GetLayout,
) -> BoardLayoutResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetLayoutInput(user.id, board_id))).value


@layout_router.put(
    "/{board_id}/layout",
    response_model=BoardLayoutResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.UNAVAILABLE,
        BoardErrorCode.INVALID_LAYOUT_SOURCE,
        BoardErrorCode.LAYOUT_TOO_LARGE,
        BoardErrorCode.LAYOUT_CONFLICT,
        BoardErrorCode.LAYOUT_REVISION_EXHAUSTED,
    ),
)
@inject
async def save_layout(
    board_id: UUID,
    form: BoardLayoutSaveForm,
    response: Response,
    *,
    user: SessionUser,
    operation: SaveLayout,
) -> BoardLayoutResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(SaveLayoutInput(user.id, board_id, form))).value


router.include_router(layout_router)
