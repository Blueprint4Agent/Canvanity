from collections.abc import AsyncIterable
from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.asset import AssetResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.asset.interface import AssetModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    chunks: AsyncIterable[bytes]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: AssetResponse


class UploadAsset(BaseUseCase[Input, Output]):
    def __init__(self, module: AssetModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.upload(data.user_id, data.canvas_id, data.chunks))
