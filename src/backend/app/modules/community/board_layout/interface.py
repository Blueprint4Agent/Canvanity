from typing import Protocol
from uuid import UUID

from app.common.domain.community.board_layout import BoardLayoutResponse, BoardLayoutSaveForm


class BoardLayoutModule(Protocol):
    async def get(self, user_id: int, board_id: UUID) -> BoardLayoutResponse: ...
    async def save(
        self, user_id: int, board_id: UUID, form: BoardLayoutSaveForm
    ) -> BoardLayoutResponse: ...
