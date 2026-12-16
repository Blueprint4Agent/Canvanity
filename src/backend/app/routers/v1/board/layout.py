from uuid import UUID

from fastapi import APIRouter, Response

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import SessionUser
from app.http.dependencies.uploads import BoardLayoutRoute
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.board_layout import BoardLayoutResponse, BoardLayoutSaveForm
from app.usecases.board.get_layout import GetLayout, Input as GetLayoutInput
from app.usecases.board.save_layout import Input as SaveLayoutInput, SaveLayout

router = APIRouter()

layout_router = APIRouter(route_class=BoardLayoutRoute)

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
    return (await operation.execute(SaveLayoutInput(user.id, board_id, form.to_domain()))).value


router.include_router(layout_router)
