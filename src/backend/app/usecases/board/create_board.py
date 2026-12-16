from dataclasses import dataclass

from app.common.domain.community.board import BoardCreateForm, BoardSummary
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    form: BoardCreateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardSummary


class CreateBoard(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.create(data.user_id, data.form))
