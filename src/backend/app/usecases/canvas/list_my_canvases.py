from dataclasses import dataclass

from app.common.domain.community.canvas_list import CanvasListQuery, CanvasListResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_list.interface import CanvasListModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    query: CanvasListQuery


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasListResponse


class ListMyCanvases(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasListModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.list(data.user_id, data.query))
