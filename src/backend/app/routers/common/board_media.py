from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.common.domain.community import board_media as domain
from app.common.domain.community.board_media import MAX_BOARD_REVISION
from app.common.domain.community.board_policy import BoardMediaSlot
from app.routers.common.form_fields import AuditReason


class BoardMediaSummary(BaseModel):
    id: UUID
    content_type: Literal["image/webp"]
    byte_size: int
    width: int
    height: int
    frame_count: int
    created_at: datetime
    url: str


class BoardMediaChangeForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0, le=MAX_BOARD_REVISION, strict=True)
    reason: AuditReason

    def to_domain(self) -> domain.BoardMediaChangeForm:
        return domain.BoardMediaChangeForm(
            expected_revision=self.expected_revision, reason=self.reason
        )


class BoardMediaMultipartError(BaseModel):
    detail: str


class BoardMediaUpdateResponse(BaseModel):
    board_id: UUID
    slot: BoardMediaSlot
    media: BoardMediaSummary | None
    board_revision: int
    changed: bool


class BoardMediaAuditChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot: BoardMediaSlot
    before_asset_id: UUID | None
    after_asset_id: UUID | None
    before_revision: int
    after_revision: int
