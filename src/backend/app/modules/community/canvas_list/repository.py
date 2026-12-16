from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.modules.community.canvas_list.interface import CanvasListQuery
from app.modules.community.common.domain.canvas_list import CanvasListData


class CanvasListRepository(Protocol):
    async def read(
        self, user_id: int, query: CanvasListQuery, before: tuple[datetime, UUID] | None
    ) -> CanvasListData: ...
