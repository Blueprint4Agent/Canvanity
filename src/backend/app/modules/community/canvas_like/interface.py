from typing import Protocol
from uuid import UUID

from app.modules.community.common.interface import CanvasLikeResult


class CanvasLikeModule(Protocol):
    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasLikeResult: ...
    async def set(self, user_id: int, canvas_id: UUID, *, liked: bool) -> CanvasLikeResult: ...
