from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.community.cleanup.interface import AssetCleanupModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    limit: int
    retry_id: UUID | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: dict


class CleanupAssets(BaseUseCase[Input, Output]):
    def __init__(self, assets: AssetCleanupModule):
        self._assets = assets

    async def execute(self, data: Input) -> Output:
        if data.retry_id is not None:
            await self._assets.retry(data.retry_id)
        counts = await self._assets.drain(limit=data.limit)
        attention = await self._assets.inventory(limit=data.limit)
        return Output({**counts, "attention": attention})


@inject
async def cleanup_assets(*, limit: int, retry_id: UUID | None, operation: CleanupAssets) -> dict:
    return (await operation.execute(Input(limit, retry_id))).value
