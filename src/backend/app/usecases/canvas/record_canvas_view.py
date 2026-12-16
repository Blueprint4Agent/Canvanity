from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas_stats import CanvasViewResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_stats.interface import CanvasStatsModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasViewResponse


class RecordCanvasView(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasStatsModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.record(data.user_id, data.canvas_id))
