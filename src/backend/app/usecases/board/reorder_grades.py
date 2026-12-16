from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_grade.interface import BoardGradeModule, BoardGradesResult
from app.modules.community.common.interface import BoardGradeOrderCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    grade_ids: list[UUID]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardGradesResult


class ReorderGrades(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardGradeOrderCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            grade_ids=data.grade_ids,
        )
        return Output(await self._module.reorder(data.user_id, data.board_id, command))
