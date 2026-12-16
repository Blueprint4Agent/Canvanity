from typing import Protocol

from app.common.domain.community.canvas_feed import CanvasFeedQuery, CanvasFeedResponse


class CanvasFeedModule(Protocol):
    async def list(
        self, user_id: int | None, query: CanvasFeedQuery, *, scope: str, subscribed: bool = False
    ) -> CanvasFeedResponse: ...
