from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.domain.community import board_layout as domain
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_layout_limits import MAX_BOARD_LAYOUT_REVISION


class LayoutModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class BoardLayoutSaveForm(LayoutModel):
    expected_revision: int = Field(strict=True, ge=0, le=MAX_BOARD_LAYOUT_REVISION)
    document: BoardLayoutDocument
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def meaningful_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Provide an audit reason.")
        return value

    def to_domain(self) -> domain.BoardLayoutSaveForm:
        return domain.BoardLayoutSaveForm(
            expected_revision=self.expected_revision, document=self.document, reason=self.reason
        )


class BoardLayoutResponse(LayoutModel):
    board_id: UUID
    document: BoardLayoutDocument
    layout_revision: int = Field(ge=0, le=MAX_BOARD_LAYOUT_REVISION)


class BoardLayoutAuditChange(LayoutModel):
    before_revision: int
    after_revision: int
    before_hash: str
    after_hash: str
    widget_count: int
