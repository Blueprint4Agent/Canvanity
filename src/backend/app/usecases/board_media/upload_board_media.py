from collections.abc import AsyncIterable
from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_media import BoardMediaChangeForm, BoardMediaUpdateResponse
from app.common.domain.community.board_policy import BoardMediaSlot
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_media.interface import BoardMediaModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    slot: BoardMediaSlot
    form: BoardMediaChangeForm
    chunks: AsyncIterable[bytes]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardMediaUpdateResponse


class UploadBoardMedia(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMediaModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.upload(
                data.user_id, data.board_id, data.slot, data.form, data.chunks
            )
        )
