from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.board.get_board_subscription import (
    GetBoardSubscription,
    Input as GetBoardSubscriptionInput,
)
from app.usecases.board.set_board_subscription import (
    Input as SetBoardSubscriptionInput,
    SetBoardSubscription,
)

from .responses import READ_ERRORS


class BoardSubscriptionResponse(BaseModel):
    subscribed: bool


router = APIRouter()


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
