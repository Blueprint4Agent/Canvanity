from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.modules.community.common.domain.canvas_feed import CanvasFeedRows
from app.modules.community.common.interface import CanvasFeedQuery


class CanvasFeedRepository(Protocol):
    async def read(
        self,
        user_id: int | None,
        query: CanvasFeedQuery,
        before: tuple[datetime, UUID] | None,
        *,
        subscribed: bool = False,
    ) -> CanvasFeedRows: ...
