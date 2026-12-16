from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.common.interface import PolicyChangeCommand
from app.modules.community.shelf.interface import ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    shelf_id: UUID
    expected_revision: int
    reason: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: int


class DeleteShelf(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = PolicyChangeCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
        )
        return Output(await self._module.delete(data.user_id, data.shelf_id, command))
