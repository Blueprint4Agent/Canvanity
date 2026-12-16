from typing import Protocol
from uuid import UUID

from app.common.domain.community.canvas_comment import (
    CommentCreateForm,
    CommentPage,
    CommentPatchForm,
    CommentQuery,
    CommentResponse,
    CommentRevisionForm,
)


class CanvasCommentModule(Protocol):
    async def list(
        self, user_id: int | None, canvas_id: UUID, query: CommentQuery
    ) -> CommentPage: ...
    async def get(
        self, user_id: int | None, canvas_id: UUID, comment_id: UUID
    ) -> CommentResponse: ...
    async def create(
        self, user_id: int, canvas_id: UUID, form: CommentCreateForm
    ) -> CommentResponse: ...
    async def change(
        self,
        user_id: int,
        canvas_id: UUID,
        comment_id: UUID,
        form: CommentPatchForm | CommentRevisionForm,
        *,
        delete: bool = False,
    ) -> CommentResponse: ...
