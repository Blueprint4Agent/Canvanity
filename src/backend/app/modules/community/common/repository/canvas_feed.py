from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.common.domain.community.canvas_feed import CanvasFeedQuery, CanvasFeedRows


class CanvasFeedRepository(Protocol):
    async def read(
        self,
        user_id: int | None,
        query: CanvasFeedQuery,
        before: tuple[datetime, UUID] | None,
        *,
        subscribed: bool = False,
    ) -> CanvasFeedRows: ...
