from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.board import (
    BoardCreateForm,
    BoardDeleteForm,
    BoardOwnershipTransferForm,
    BoardOwnershipTransferResponse,
    BoardPageResponse,
    BoardSettingsPatchForm,
    BoardSummary,
    BoardUpdateResponse,
)
from app.routers.common.board_home import BoardHomeResponse
from app.usecases.board.create_board import CreateBoard, Input as CreateBoardInput
from app.usecases.board.delete_empty_board import DeleteEmptyBoard, Input as DeleteEmptyBoardInput
from app.usecases.board.get_board_home import GetBoardHome, Input as GetBoardHomeInput
from app.usecases.board.list_boards import Input as ListBoardsInput, ListBoards
from app.usecases.board.transfer_board_ownership import (
    Input as TransferBoardOwnershipInput,
    TransferBoardOwnership,
)
from app.usecases.board.update_board import Input as UpdateBoardInput, UpdateBoard

from .responses import READ_ERRORS

router = APIRouter()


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
    board = (await operation.execute(CreateBoardInput(user.id, form.to_domain()))).value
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
    return (await operation.execute(UpdateBoardInput(user.id, board_id, form.to_domain()))).value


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
    await operation.execute(DeleteEmptyBoardInput(user.id, board_id, form.to_domain()))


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
    return (
        await operation.execute(TransferBoardOwnershipInput(user.id, board_id, form.to_domain()))
    ).value
