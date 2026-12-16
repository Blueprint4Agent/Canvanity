from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from app.modules.community.common.interface import CanvasResult


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListQuery:
    status: Literal["draft", "trashed", "all"] = "draft"
    publication: Literal["all", "published", "unpublished"] = "all"
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    sort: Literal["last_modified"] = "last_modified"
    limit: int = 20
    cursor: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListItem(CanvasResult):
    document_updated_at: datetime
    last_modified_at: datetime
    trash_expires_at: datetime | None
    trash_expired: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasListResult:
    items: list[CanvasListItem]
    as_of: datetime
    next_cursor: str | None = None


class CanvasListModule(Protocol):
    async def list(self, user_id: int, query: CanvasListQuery) -> CanvasListResult: ...
