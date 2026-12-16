from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_grade.interface import BoardGradeModule, BoardGradeResult
from app.modules.community.common.interface import BoardGradeCreateCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    name: str
    rank: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardGradeResult


class CreateGrade(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardGradeCreateCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            name=data.name,
            rank=data.rank,
        )
        return Output(await self._module.create(data.user_id, data.board_id, command))
