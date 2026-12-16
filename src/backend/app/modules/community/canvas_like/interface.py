from typing import Protocol
from uuid import UUID

from app.common.domain.community.canvas import CanvasLikeResponse


class CanvasLikeModule(Protocol):
    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasLikeResponse: ...
    async def set(self, user_id: int, canvas_id: UUID, *, liked: bool) -> CanvasLikeResponse: ...
