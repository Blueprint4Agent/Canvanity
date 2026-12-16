from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_comment.interface import (
    CanvasCommentModule,
    CommentPage,
    CommentQuery,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    canvas_id: UUID
    status: Literal["visible", "all"] = "visible"
    limit: int = 20
    cursor: str | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CommentPage


class ListCanvasComments(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        query = CommentQuery(status=data.status, limit=data.limit, cursor=data.cursor)
        return Output(await self._module.list(data.user_id, data.canvas_id, query))
