from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas_fields import CanvasVisibility
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule
from app.modules.community.common.interface import CanvasPatchCommand, CanvasResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    expected_revision: int
    title: str | None = None
    summary: str | None = None
    shelf_id: UUID | None = None
    visibility: CanvasVisibility | None = None
    tag_ids: list[UUID] | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasResult


class ChangeCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = CanvasPatchCommand(
            expected_revision=data.expected_revision,
            title=data.title,
            summary=data.summary,
            shelf_id=data.shelf_id,
            visibility=data.visibility,
            tag_ids=data.tag_ids,
        )
        return Output(await self._module.change(data.user_id, data.canvas_id, form))
