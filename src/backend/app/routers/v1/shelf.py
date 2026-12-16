from uuid import UUID

from fastapi import APIRouter, Response, status

from app.common.community_errors import BoardErrorCode, ShelfErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.board import (
    BoardPoliciesForm,
    BoardPoliciesResponse,
    PolicyChangeForm,
    ShelfCreateForm,
    ShelfOrderForm,
    ShelfPatchForm,
    ShelfPoliciesForm,
    ShelfPoliciesResponse,
    ShelfResponse,
    ShelvesResponse,
)
from app.usecases.shelf.board_policies import BoardPolicies, Input as BoardPoliciesInput
from app.usecases.shelf.change_shelf import ChangeShelf, Input as ChangeShelfInput
from app.usecases.shelf.create_shelf import CreateShelf, Input as CreateShelfInput
from app.usecases.shelf.delete_shelf import DeleteShelf, Input as DeleteShelfInput
from app.usecases.shelf.get_shelf import GetShelf, Input as GetShelfInput
from app.usecases.shelf.list_shelves import Input as ListShelvesInput, ListShelves
from app.usecases.shelf.reorder_shelves import Input as ReorderShelvesInput, ReorderShelves
from app.usecases.shelf.set_board_policies import Input as SetBoardPoliciesInput, SetBoardPolicies
from app.usecases.shelf.set_shelf_policies import Input as SetShelfPoliciesInput, SetShelfPolicies
from app.usecases.shelf.shelf_policies import Input as ShelfPoliciesInput, ShelfPolicies

router = APIRouter()


def _responses(*codes: ShelfErrorCode, write: bool = False) -> dict:
    board_codes = [BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE]
    if write:
        board_codes.extend([BoardErrorCode.CONFLICT, BoardErrorCode.INVALID_GRADE])
    return error_responses(*board_codes, ShelfErrorCode.NOT_FOUND, *codes)


@router.get(
    "/boards/{board_id}/shelves",
    response_model=ShelvesResponse,
    openapi_extra={"security": [{}]},
    responses=_responses(),
)
@inject
async def list_shelves(
    board_id: UUID,
    response: Response,
    manage: bool = False,
    *,
    user: OptionalTokenUser,
    operation: ListShelves,
) -> ShelvesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListShelvesInput(user.id if user else None, board_id, manage=manage)
        )
    ).value


@router.get(
    "/shelves/{shelf_id}",
    response_model=ShelfResponse,
    openapi_extra={"security": [{}]},
    responses=_responses(),
)
@inject
async def get_shelf(
    shelf_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetShelf,
) -> ShelfResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetShelfInput(user.id if user else None, shelf_id))).value


@router.post(
    "/boards/{board_id}/shelves",
    response_model=ShelfResponse,
    status_code=status.HTTP_201_CREATED,
    responses=_responses(ShelfErrorCode.SLUG_TAKEN, ShelfErrorCode.LIMIT_REACHED, write=True),
)
@inject
async def create_shelf(
    board_id: UUID,
    form: ShelfCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateShelf,
) -> ShelfResponse:
    result = (await operation.execute(CreateShelfInput(user.id, board_id, form.to_domain()))).value
    response.headers["Location"] = f"/api/v1/shelves/{result.shelf.id}"
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.patch(
    "/shelves/{shelf_id}",
    response_model=ShelfResponse,
    responses=_responses(ShelfErrorCode.SLUG_TAKEN, write=True),
)
@inject
async def change_shelf(
    shelf_id: UUID,
    form: ShelfPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeShelf,
) -> ShelfResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ChangeShelfInput(user.id, shelf_id, form.to_domain()))).value


@router.delete(
    "/shelves/{shelf_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_responses(ShelfErrorCode.PROTECTED, ShelfErrorCode.NOT_EMPTY, write=True),
)
@inject
async def delete_shelf(
    shelf_id: UUID,
    form: PolicyChangeForm,
    response: Response,
    *,
    user: SessionUser,
    operation: DeleteShelf,
) -> None:
    revision = (
        await operation.execute(DeleteShelfInput(user.id, shelf_id, form.to_domain()))
    ).value
    response.headers["X-Board-Revision"] = str(revision)
    response.headers["Cache-Control"] = "private, no-store"


@router.patch(
    "/boards/{board_id}/shelves/order",
    response_model=ShelvesResponse,
    responses=_responses(ShelfErrorCode.INVALID_ORDER, write=True),
)
@inject
async def reorder_shelves(
    board_id: UUID,
    form: ShelfOrderForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ReorderShelves,
) -> ShelvesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ReorderShelvesInput(user.id, board_id, form.to_domain()))).value


@router.get(
    "/boards/{board_id}/policies", response_model=BoardPoliciesResponse, responses=_responses()
)
@inject
async def board_policies(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: BoardPolicies,
) -> BoardPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(BoardPoliciesInput(user.id, board_id))).value


@router.put(
    "/boards/{board_id}/policies",
    response_model=BoardPoliciesResponse,
    responses=_responses(write=True),
)
@inject
async def set_board_policies(
    board_id: UUID,
    form: BoardPoliciesForm,
    response: Response,
    *,
    user: SessionUser,
    operation: SetBoardPolicies,
) -> BoardPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(SetBoardPoliciesInput(user.id, board_id, form.to_domain()))
    ).value


@router.get(
    "/shelves/{shelf_id}/policies", response_model=ShelfPoliciesResponse, responses=_responses()
)
@inject
async def shelf_policies(
    shelf_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: ShelfPolicies,
) -> ShelfPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ShelfPoliciesInput(user.id, shelf_id))).value


@router.put(
    "/shelves/{shelf_id}/policies",
    response_model=ShelfPoliciesResponse,
    responses=_responses(ShelfErrorCode.INVALID_POLICY, write=True),
)
@inject
async def set_shelf_policies(
    shelf_id: UUID,
    form: ShelfPoliciesForm,
    response: Response,
    *,
    user: SessionUser,
    operation: SetShelfPolicies,
) -> ShelfPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(SetShelfPoliciesInput(user.id, shelf_id, form.to_domain()))
    ).value
