from collections.abc import AsyncIterable
from dataclasses import dataclass
from uuid import UUID

from app.common.community.asset import AssetResponse
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.asset.interface import AssetModule

from .result import Result


@dataclass(frozen=True, slots=True)
class UploadAssetInput(BaseInput):
    user_id: int
    canvas_id: UUID
    chunks: AsyncIterable[bytes]


class UploadAsset(BaseUseCase[UploadAssetInput, Result[AssetResponse]]):
    def __init__(self, module: AssetModule):
        self._module = module

    async def execute(self, data: UploadAssetInput) -> Result[AssetResponse]:
        return Result(await self._module.upload(data.user_id, data.canvas_id, data.chunks))


@dataclass(frozen=True, slots=True)
class ReadAssetInput(BaseInput):
    user_id: int | None
    canvas_id: UUID
    asset_id: UUID
    view: str | None = None


class ReadAsset(BaseUseCase[ReadAssetInput, Result[bytes]]):
    def __init__(self, module: AssetModule):
        self._module = module

    async def execute(self, data: ReadAssetInput) -> Result[bytes]:
        return Result(
            await self._module.read(data.user_id, data.canvas_id, data.asset_id, view=data.view)
        )


@dataclass(frozen=True, slots=True)
class DeleteAssetInput(BaseInput):
    user_id: int
    canvas_id: UUID
    asset_id: UUID


class DeleteAsset(BaseUseCase[DeleteAssetInput, Result[None]]):
    def __init__(self, module: AssetModule):
        self._module = module

    async def execute(self, data: DeleteAssetInput) -> Result[None]:
        return Result(await self._module.delete(data.user_id, data.canvas_id, data.asset_id))
