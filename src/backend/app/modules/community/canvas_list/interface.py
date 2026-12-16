from typing import Protocol

from app.common.domain.community.canvas_list import CanvasListQuery, CanvasListResponse


class CanvasListModule(Protocol):
    async def list(self, user_id: int, query: CanvasListQuery) -> CanvasListResponse: ...
