from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_policy import BoardMediaSlot
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_media.interface import BoardMediaModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    board_id: UUID
    slot: BoardMediaSlot
    asset_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: bytes


class ReadBoardMedia(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMediaModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.read(data.user_id, data.board_id, data.slot, data.asset_id)
        )
