from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.common.domain.community import canvas_feed as domain
from app.routers.common.canvas import CanvasPublicationInfo, CanvasPublicationMetadata


class CanvasFeedFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=20, ge=1, le=100)
    sort: Literal["latest"] = "latest"
    interest_id: str | None = Field(
        default=None, min_length=2, max_length=40, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    tag_id: UUID | None = None
    cursor: str | None = Field(default=None, min_length=1, max_length=2048)

    def to_domain(
        self, *, board_id: UUID | None = None, shelf_id: UUID | None = None
    ) -> domain.CanvasFeedQuery:
        return domain.CanvasFeedQuery(
            limit=self.limit,
            sort=self.sort,
            interest_id=self.interest_id,
            tag_id=self.tag_id,
            cursor=self.cursor,
            board_id=board_id,
            shelf_id=shelf_id,
        )


class CanvasFeedQuery(CanvasFeedFilters):
    board_id: UUID | None = None
    shelf_id: UUID | None = None


class CanvasFeedLocation(BaseModel):
    id: UUID
    slug: str
    name: str


class CanvasFeedItem(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    board: CanvasFeedLocation
    shelf: CanvasFeedLocation
    view: Literal["publication"] = "publication"


class CanvasFeedResponse(BaseModel):
    items: list[CanvasFeedItem]
    next_cursor: str | None = None
