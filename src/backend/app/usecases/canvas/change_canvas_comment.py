from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_comment.interface import (
    CanvasCommentModule,
    CommentPatchCommand,
    CommentResult,
    CommentRevisionCommand,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    comment_id: UUID
    expected_revision: int
    body: str | None = None
    status: Literal["visible", "hidden"] | None = None
    reason: str | None = None
    delete: bool = False


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CommentResult


class ChangeCanvasComment(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        if data.delete and data.body is None and data.status is None and data.reason is None:
            form = CommentRevisionCommand(expected_revision=data.expected_revision)
        else:
            form = CommentPatchCommand(
                expected_revision=data.expected_revision,
                body=data.body,
                status=data.status,
                reason=data.reason,
            )
        return Output(
            await self._module.change(
                data.user_id, data.canvas_id, data.comment_id, form, delete=data.delete
            )
        )
