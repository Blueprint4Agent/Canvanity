from uuid import UUID

from fastapi import APIRouter, Response, status

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.board import (
    MembershipSummary,
)
from app.usecases.board.join_board import Input as JoinBoardInput, JoinBoard
from app.usecases.board.leave_board import Input as LeaveBoardInput, LeaveBoard

router = APIRouter()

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
