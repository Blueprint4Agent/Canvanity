from dataclasses import dataclass
from uuid import UUID

from app.common.community.board import (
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
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.board.interface import ShelfModule

from .result import Result


@dataclass(frozen=True, slots=True)
class ListShelvesInput(BaseInput):
    user_id: int | None
    board_id: UUID
    manage: bool = False


class ListShelves(BaseUseCase[ListShelvesInput, Result[ShelvesResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: ListShelvesInput) -> Result[ShelvesResponse]:
        return Result(await self._module.list(data.user_id, data.board_id, manage=data.manage))


@dataclass(frozen=True, slots=True)
class GetShelfInput(BaseInput):
    user_id: int | None
    shelf_id: UUID


class GetShelf(BaseUseCase[GetShelfInput, Result[ShelfResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: GetShelfInput) -> Result[ShelfResponse]:
        return Result(await self._module.get(data.user_id, data.shelf_id))


@dataclass(frozen=True, slots=True)
class CreateShelfInput(BaseInput):
    user_id: int
    board_id: UUID
    form: ShelfCreateForm


class CreateShelf(BaseUseCase[CreateShelfInput, Result[ShelfResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: CreateShelfInput) -> Result[ShelfResponse]:
        return Result(await self._module.create(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class ChangeShelfInput(BaseInput):
    user_id: int
    shelf_id: UUID
    form: ShelfPatchForm


class ChangeShelf(BaseUseCase[ChangeShelfInput, Result[ShelfResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: ChangeShelfInput) -> Result[ShelfResponse]:
        return Result(await self._module.change(data.user_id, data.shelf_id, data.form))


@dataclass(frozen=True, slots=True)
class DeleteShelfInput(BaseInput):
    user_id: int
    shelf_id: UUID
    form: PolicyChangeForm


class DeleteShelf(BaseUseCase[DeleteShelfInput, Result[int]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: DeleteShelfInput) -> Result[int]:
        return Result(await self._module.delete(data.user_id, data.shelf_id, data.form))


@dataclass(frozen=True, slots=True)
class ReorderShelvesInput(BaseInput):
    user_id: int
    board_id: UUID
    form: ShelfOrderForm


class ReorderShelves(BaseUseCase[ReorderShelvesInput, Result[ShelvesResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: ReorderShelvesInput) -> Result[ShelvesResponse]:
        return Result(await self._module.reorder(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class BoardPoliciesInput(BaseInput):
    user_id: int
    board_id: UUID


class BoardPolicies(BaseUseCase[BoardPoliciesInput, Result[BoardPoliciesResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: BoardPoliciesInput) -> Result[BoardPoliciesResponse]:
        return Result(await self._module.board_policies(data.user_id, data.board_id))


@dataclass(frozen=True, slots=True)
class SetBoardPoliciesInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardPoliciesForm


class SetBoardPolicies(BaseUseCase[SetBoardPoliciesInput, Result[BoardPoliciesResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: SetBoardPoliciesInput) -> Result[BoardPoliciesResponse]:
        return Result(await self._module.set_board_policies(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class ShelfPoliciesInput(BaseInput):
    user_id: int
    shelf_id: UUID


class ShelfPolicies(BaseUseCase[ShelfPoliciesInput, Result[ShelfPoliciesResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: ShelfPoliciesInput) -> Result[ShelfPoliciesResponse]:
        return Result(await self._module.shelf_policies(data.user_id, data.shelf_id))


@dataclass(frozen=True, slots=True)
class SetShelfPoliciesInput(BaseInput):
    user_id: int
    shelf_id: UUID
    form: ShelfPoliciesForm


class SetShelfPolicies(BaseUseCase[SetShelfPoliciesInput, Result[ShelfPoliciesResponse]]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: SetShelfPoliciesInput) -> Result[ShelfPoliciesResponse]:
        return Result(await self._module.set_shelf_policies(data.user_id, data.shelf_id, data.form))
