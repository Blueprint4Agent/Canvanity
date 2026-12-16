from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas import CanvasPatchForm, CanvasResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasPatchForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasResponse


class ChangeCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.change(data.user_id, data.canvas_id, data.form))
