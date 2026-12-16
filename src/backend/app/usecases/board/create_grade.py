from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import BoardGradeCreateForm, BoardGradeResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_grade.interface import BoardGradeModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardGradeCreateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardGradeResponse


class CreateGrade(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.create(data.user_id, data.board_id, data.form))
