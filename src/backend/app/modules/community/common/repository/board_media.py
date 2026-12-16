from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from app.common.domain.community.board_media import BoardMediaUpdateResponse
from app.common.domain.community.board_policy import BoardMediaSlot
from app.modules.community.common.domain.canvas_access import BoardAccessReader
from app.modules.community.common.domain.entity import Board, BoardMediaAsset


class BoardMediaTransaction(Protocol):
    @property
    def board(self) -> BoardAccessReader: ...
    async def account_active(self, user_id: int) -> bool: ...
    async def current(
        self, board_id: UUID, slot: BoardMediaSlot, asset_id: UUID
    ) -> BoardMediaAsset | None: ...
    async def reserve(
        self,
        board: Board,
        user_id: int,
        *,
        id: UUID,
        slot: BoardMediaSlot,
        object_key: str,
        storage_fingerprint: str,
        storage_location: dict[str, str],
        byte_size: int,
        width: int,
        height: int,
        frame_count: int,
        sha256: str,
    ) -> BoardMediaAsset: ...
    async def select(
        self, board: Board, actor_id: int, slot: BoardMediaSlot, asset_id: UUID | None, reason: str
    ) -> BoardMediaUpdateResponse: ...


class BoardMediaRepository(Protocol):
    def transaction(
        self, *, write: bool = True
    ) -> AbstractAsyncContextManager[BoardMediaTransaction]: ...
    async def upload_failed(self, asset_id: UUID) -> None: ...
