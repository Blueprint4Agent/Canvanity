from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas import CanvasCreateForm, CanvasResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    form: CanvasCreateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasResponse


class CreateCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.create(data.user_id, data.board_id, data.form))
