from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas_comment import CommentResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_comment.interface import CanvasCommentModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    canvas_id: UUID
    comment_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CommentResponse


class GetCanvasComment(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.get(data.user_id, data.canvas_id, data.comment_id))
