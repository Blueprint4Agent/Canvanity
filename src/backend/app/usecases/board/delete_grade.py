from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_grade.interface import BoardGradeModule, BoardGradesResult
from app.modules.community.common.interface import BoardGradeDeleteCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    grade_id: UUID
    expected_revision: int
    reason: str
    replacement_grade_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardGradesResult


class DeleteGrade(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardGradeDeleteCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            replacement_grade_id=data.replacement_grade_id,
        )
        return Output(
            await self._module.delete(data.user_id, data.board_id, data.grade_id, command)
        )
