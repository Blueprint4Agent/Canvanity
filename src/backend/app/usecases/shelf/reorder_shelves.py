from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import ShelfOrderForm, ShelvesResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.shelf.interface import ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    form: ShelfOrderForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelvesResponse


class ReorderShelves(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.reorder(data.user_id, data.board_id, data.form))
