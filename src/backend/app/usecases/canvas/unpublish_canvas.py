from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas import (
    CanvasPublicationMutationResponse,
    CanvasUnpublishForm,
)
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasUnpublishForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasPublicationMutationResponse


class UnpublishCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.unpublish(data.user_id, data.canvas_id, data.form))
