from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule
from app.modules.community.common.interface import CanvasRevisionCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    expected_revision: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: int


class TrashCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = CanvasRevisionCommand(expected_revision=data.expected_revision)
        return Output(await self._module.trash(data.user_id, data.canvas_id, form))
