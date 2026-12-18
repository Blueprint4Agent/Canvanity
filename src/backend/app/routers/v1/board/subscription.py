from uuid import UUID

from fastapi import APIRouter, Depends

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import ResponseModel
from app.usecases.board.get_board_subscription import (
    GetBoardSubscription,
    Input as GetBoardSubscriptionInput,
)
from app.usecases.board.set_board_subscription import (
    Input as SetBoardSubscriptionInput,
    SetBoardSubscription,
)

from .responses import READ_ERRORS


class BoardSubscriptionResponse(ResponseModel):
    subscribed: bool


router = APIRouter(dependencies=[Depends(private_no_store)])


@router.get(
    "/{board_id}/subscription", response_model=BoardSubscriptionResponse, responses=READ_ERRORS
)
@inject
async def get_board_subscription(
    board_id: UUID,
    *,
    user: SessionUser,
    operation: GetBoardSubscription,
) -> BoardSubscriptionResponse:
    output = await operation.execute(GetBoardSubscriptionInput(user.id, board_id))
    return BoardSubscriptionResponse.model_validate(output.value)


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
    *,
    user: SessionUser,
    operation: SetBoardSubscription,
) -> BoardSubscriptionResponse:
    output = await operation.execute(SetBoardSubscriptionInput(user.id, board_id, subscribed=True))
    return BoardSubscriptionResponse.model_validate(output.value)


@router.delete(
    "/{board_id}/subscription", response_model=BoardSubscriptionResponse, responses=READ_ERRORS
)
@inject
async def unsubscribe_board(
    board_id: UUID,
    *,
    user: SessionUser,
    operation: SetBoardSubscription,
) -> BoardSubscriptionResponse:
    output = await operation.execute(SetBoardSubscriptionInput(user.id, board_id, subscribed=False))
    return BoardSubscriptionResponse.model_validate(output.value)
