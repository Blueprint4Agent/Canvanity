from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.modules.community.canvas_comment.interface import CommentQuery
from app.modules.community.common.domain.canvas_access import CanvasAccessReader
from app.modules.community.common.domain.entity import CanvasComment


class CommentTransaction(CanvasAccessReader, Protocol):
    async def comment(self, canvas_id: UUID, comment_id: UUID) -> CanvasComment | None: ...
    async def comments(
        self, canvas_id: UUID, query: CommentQuery, before: tuple[datetime, UUID] | None
    ) -> list[CanvasComment]: ...
    async def add_comment(self, canvas_id: UUID, user_id: int, body: str) -> CanvasComment: ...
    async def change_comment(
        self,
        row: CanvasComment,
        *,
        body: str | None = None,
        status: str | None = None,
        actor_id: int | None = None,
        reason: str | None = None,
    ) -> None: ...


class CommentRepository(Protocol):
    def transaction(
        self, *, write: bool = True
    ) -> AbstractAsyncContextManager[CommentTransaction]: ...
