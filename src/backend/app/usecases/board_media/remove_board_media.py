from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_policy import BoardMediaSlot
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_media.interface import BoardMediaChangeCommand, BoardMediaModule
from app.modules.community.common.interface import BoardMediaUpdateResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    slot: BoardMediaSlot
    expected_revision: int
    reason: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardMediaUpdateResult


class RemoveBoardMedia(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMediaModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardMediaChangeCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
        )
        return Output(await self._module.remove(data.user_id, data.board_id, data.slot, command))
