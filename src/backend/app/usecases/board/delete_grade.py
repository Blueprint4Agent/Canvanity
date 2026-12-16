from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import BoardGradeDeleteForm, BoardGradesResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_grade.interface import BoardGradeModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    grade_id: UUID
    form: BoardGradeDeleteForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardGradesResponse


class DeleteGrade(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.delete(data.user_id, data.board_id, data.grade_id, data.form)
        )
