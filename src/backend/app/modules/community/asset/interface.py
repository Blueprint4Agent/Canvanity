from collections.abc import AsyncIterable
from typing import Protocol
from uuid import UUID

from app.common.community.asset import AssetResponse
from app.common.community.board_media import (
    BoardMediaChangeForm,
    BoardMediaSlot,
    BoardMediaUpdateResponse,
)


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


class AssetModule(Protocol):
    async def upload(
        self, user_id: int, canvas_id: UUID, chunks: AsyncIterable[bytes]
    ) -> AssetResponse: ...
    async def read(
        self, user_id: int | None, canvas_id: UUID, asset_id: UUID, *, view: str | None = None
    ) -> bytes: ...
    async def delete(self, user_id: int, canvas_id: UUID, asset_id: UUID) -> None: ...
