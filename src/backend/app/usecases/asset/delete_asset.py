from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.asset.interface import AssetModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    asset_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: None


class DeleteAsset(BaseUseCase[Input, Output]):
    def __init__(self, module: AssetModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.delete(data.user_id, data.canvas_id, data.asset_id))
