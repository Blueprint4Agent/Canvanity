from collections.abc import AsyncIterable
from typing import Protocol
from uuid import UUID

from app.common.domain.community.board_media import BoardMediaChangeForm, BoardMediaUpdateResponse
from app.common.domain.community.board_policy import BoardMediaSlot


class BoardMediaModule(Protocol):
    async def upload(
        self,
        user_id: int,
        board_id: UUID,
        slot: BoardMediaSlot,
        form: BoardMediaChangeForm,
        chunks: AsyncIterable[bytes],
    ) -> BoardMediaUpdateResponse: ...
    async def remove(
        self, user_id: int, board_id: UUID, slot: BoardMediaSlot, form: BoardMediaChangeForm
    ) -> BoardMediaUpdateResponse: ...
    async def read(
        self, user_id: int | None, board_id: UUID, slot: BoardMediaSlot, asset_id: UUID
    ) -> bytes: ...
