from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas_document import CanvasContent
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasDocumentSaveResult, CanvasModule
from app.modules.community.common.interface import CanvasDocumentSaveCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    expected_revision: int
    document: CanvasContent


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasDocumentSaveResult


class SaveCanvasDocument(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = CanvasDocumentSaveCommand(
            expected_revision=data.expected_revision, document=data.document
        )
        return Output(await self._module.save_document(data.user_id, data.canvas_id, form))
