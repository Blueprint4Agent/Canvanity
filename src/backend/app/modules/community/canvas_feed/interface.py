from dataclasses import dataclass
from typing import Protocol

from app.modules.community.common.interface import CanvasFeedItem, CanvasFeedQuery


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedResult:
    items: list[CanvasFeedItem]
    next_cursor: str | None = None


class CanvasFeedModule(Protocol):
    async def list(
        self, user_id: int | None, query: CanvasFeedQuery, *, scope: str, subscribed: bool = False
    ) -> CanvasFeedResult: ...
