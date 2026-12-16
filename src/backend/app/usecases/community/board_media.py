from collections.abc import AsyncIterable
from dataclasses import dataclass
from uuid import UUID

from app.common.community.board_media import (
    BoardMediaChangeForm,
    BoardMediaSlot,
    BoardMediaUpdateResponse,
)
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.asset.interface import BoardMediaModule

from .result import Result


@dataclass(frozen=True, slots=True)
class UploadBoardMediaInput(BaseInput):
    user_id: int
    board_id: UUID
    slot: BoardMediaSlot
    form: BoardMediaChangeForm
    chunks: AsyncIterable[bytes]


class UploadBoardMedia(BaseUseCase[UploadBoardMediaInput, Result[BoardMediaUpdateResponse]]):
    def __init__(self, module: BoardMediaModule):
        self._module = module

    async def execute(self, data: UploadBoardMediaInput) -> Result[BoardMediaUpdateResponse]:
        return Result(
            await self._module.upload(
                data.user_id, data.board_id, data.slot, data.form, data.chunks
            )
        )


@dataclass(frozen=True, slots=True)
class RemoveBoardMediaInput(BaseInput):
    user_id: int
    board_id: UUID
    slot: BoardMediaSlot
    form: BoardMediaChangeForm


class RemoveBoardMedia(BaseUseCase[RemoveBoardMediaInput, Result[BoardMediaUpdateResponse]]):
    def __init__(self, module: BoardMediaModule):
        self._module = module

    async def execute(self, data: RemoveBoardMediaInput) -> Result[BoardMediaUpdateResponse]:
        return Result(await self._module.remove(data.user_id, data.board_id, data.slot, data.form))


@dataclass(frozen=True, slots=True)
class ReadBoardMediaInput(BaseInput):
    user_id: int | None
    board_id: UUID
    slot: BoardMediaSlot
    asset_id: UUID


class ReadBoardMedia(BaseUseCase[ReadBoardMediaInput, Result[bytes]]):
    def __init__(self, module: BoardMediaModule):
        self._module = module

    async def execute(self, data: ReadBoardMediaInput) -> Result[bytes]:
        return Result(
            await self._module.read(data.user_id, data.board_id, data.slot, data.asset_id)
        )
