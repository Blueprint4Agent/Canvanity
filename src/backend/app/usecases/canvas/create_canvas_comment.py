from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas_comment import CommentCreateForm, CommentResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_comment.interface import CanvasCommentModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CommentCreateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CommentResponse


class CreateCanvasComment(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.create(data.user_id, data.canvas_id, data.form))
