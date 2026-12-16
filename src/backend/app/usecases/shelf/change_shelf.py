from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import ShelfPatchForm, ShelfResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.shelf.interface import ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    shelf_id: UUID
    form: ShelfPatchForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelfResponse


class ChangeShelf(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.change(data.user_id, data.shelf_id, data.form))
