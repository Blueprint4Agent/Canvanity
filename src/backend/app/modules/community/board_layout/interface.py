from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.modules.community.common.interface import BoardLayoutSaveCommand


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardLayoutResult:
    board_id: UUID
    document: BoardLayoutDocument
    layout_revision: int


class BoardLayoutModule(Protocol):
    async def get(self, user_id: int, board_id: UUID) -> BoardLayoutResult: ...
    async def save(
        self, user_id: int, board_id: UUID, form: BoardLayoutSaveCommand
    ) -> BoardLayoutResult: ...
