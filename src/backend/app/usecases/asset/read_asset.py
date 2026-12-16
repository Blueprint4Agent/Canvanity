from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.asset.interface import AssetModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    canvas_id: UUID
    asset_id: UUID
    view: str | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: bytes


class ReadAsset(BaseUseCase[Input, Output]):
    def __init__(self, module: AssetModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.read(data.user_id, data.canvas_id, data.asset_id, view=data.view)
        )
