from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule
from app.modules.community.common.interface import CanvasResult, CanvasRevisionCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    expected_revision: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasResult


class RestoreCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = CanvasRevisionCommand(expected_revision=data.expected_revision)
        return Output(await self._module.restore(data.user_id, data.canvas_id, form))
