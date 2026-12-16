from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import (
    CanvasDocumentResult,
    CanvasModule,
    CanvasPublicationDocumentResult,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    canvas_id: UUID
    view: str | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasDocumentResult | CanvasPublicationDocumentResult


class GetCanvasDocument(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.document(data.user_id, data.canvas_id, view=data.view))
