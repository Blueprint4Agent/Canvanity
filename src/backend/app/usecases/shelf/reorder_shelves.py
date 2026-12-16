from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.common.interface import ShelfOrderCommand
from app.modules.community.shelf.interface import ShelfModule, ShelvesResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    shelf_ids: list[UUID]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelvesResult


class ReorderShelves(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = ShelfOrderCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            shelf_ids=data.shelf_ids,
        )
        return Output(await self._module.reorder(data.user_id, data.board_id, command))
