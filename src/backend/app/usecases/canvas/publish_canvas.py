from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule, CanvasPublicationMutationResult
from app.modules.community.common.interface import CanvasPublishCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    expected_metadata_revision: int
    expected_document_revision: int
    expected_publication_revision: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasPublicationMutationResult


class PublishCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = CanvasPublishCommand(
            expected_metadata_revision=data.expected_metadata_revision,
            expected_document_revision=data.expected_document_revision,
            expected_publication_revision=data.expected_publication_revision,
        )
        return Output(await self._module.publish(data.user_id, data.canvas_id, form))
