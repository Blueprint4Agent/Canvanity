from dataclasses import dataclass, field
from uuid import UUID

from app.common.domain.community.canvas_fields import CanvasVisibility
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas.interface import CanvasModule
from app.modules.community.common.interface import CanvasCreateCommand, CanvasResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    shelf_id: UUID
    title: str
    summary: str = ""
    visibility: CanvasVisibility = "members"
    tag_ids: list[UUID] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasResult


class CreateCanvas(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = CanvasCreateCommand(
            shelf_id=data.shelf_id,
            title=data.title,
            summary=data.summary,
            visibility=data.visibility,
            tag_ids=data.tag_ids,
        )
        return Output(await self._module.create(data.user_id, data.board_id, form))
