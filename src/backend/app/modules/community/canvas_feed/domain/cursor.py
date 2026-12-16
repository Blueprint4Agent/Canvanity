from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from app.modules.community.common.domain.canvas_cursor import cursor_fields


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasFeedCursor:
    v: int
    domain: Literal["canvas-publication-feed"]
    scope: str
    sort: Literal["latest"]
    filter_hash: str
    published_at: datetime
    canvas_id: UUID

    @classmethod
    def parse(cls, data: dict) -> "CanvasFeedCursor":
        published_at, canvas_id = cursor_fields(cls, data, "published_at")
        if data["domain"] != "canvas-publication-feed" or data["sort"] != "latest":
            raise ValueError("Unexpected feed cursor domain or sort.")
        if not isinstance(data["scope"], str) or not 1 <= len(data["scope"]) <= 80:
            raise ValueError("Invalid feed cursor scope.")
        return cls(**{**data, "published_at": published_at, "canvas_id": canvas_id})
