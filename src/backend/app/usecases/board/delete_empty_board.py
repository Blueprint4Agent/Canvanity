from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardDeleteCommand, BoardModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    confirm_slug: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: None


class DeleteEmptyBoard(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardDeleteCommand(
            expected_revision=data.expected_revision,
            confirm_slug=data.confirm_slug,
        )
        return Output(await self._module.delete_board(data.user_id, data.board_id, command))
