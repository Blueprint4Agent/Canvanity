from dataclasses import dataclass
from uuid import UUID

from .board_layout_document import BoardLayoutDocument


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardLayoutSaveForm:
    expected_revision: int
    document: BoardLayoutDocument
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardLayoutResponse:
    board_id: UUID
    document: BoardLayoutDocument
    layout_revision: int
