from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_grade.interface import BoardGradeModule, BoardGradeResult
from app.modules.community.common.interface import BoardGradePatchCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    grade_id: UUID
    expected_revision: int
    reason: str
    name: str | None = None
    is_default: Literal[True] | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardGradeResult


class ChangeGrade(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardGradePatchCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            name=data.name,
            is_default=data.is_default,
        )
        return Output(
            await self._module.change(data.user_id, data.board_id, data.grade_id, command)
        )
