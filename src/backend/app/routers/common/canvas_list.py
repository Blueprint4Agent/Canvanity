from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.common.domain.community import canvas_list as domain
from app.routers.common.canvas import CanvasResponse


class CanvasListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["draft", "trashed", "all"] = "draft"
    publication: Literal["all", "published", "unpublished"] = "all"
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    sort: Literal["last_modified"] = "last_modified"
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=2048)

    def to_domain(self) -> domain.CanvasListQuery:
        return domain.CanvasListQuery(
            status=self.status,
            publication=self.publication,
            board_id=self.board_id,
            shelf_id=self.shelf_id,
            sort=self.sort,
            limit=self.limit,
            cursor=self.cursor,
        )


class CanvasListItem(CanvasResponse):
    document_updated_at: datetime
    last_modified_at: datetime
    trash_expires_at: datetime | None
    trash_expired: bool


class CanvasListResponse(BaseModel):
    items: list[CanvasListItem]
    as_of: datetime
    next_cursor: str | None = None
