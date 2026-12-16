from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import ShelvesResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.shelf.interface import ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    board_id: UUID
    manage: bool = False


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelvesResponse


class ListShelves(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.list(data.user_id, data.board_id, manage=data.manage))
