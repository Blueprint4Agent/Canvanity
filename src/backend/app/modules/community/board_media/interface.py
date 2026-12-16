from collections.abc import AsyncIterable
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.common.domain.community.board_policy import BoardMediaSlot
from app.common.domain.community.values import MAX_INT32
from app.modules.community.common.domain.values import AuditReason, Revision
from app.modules.community.common.interface import BoardMediaUpdateResult


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardMediaChangeCommand:
    expected_revision: int
    reason: str

    def __post_init__(self) -> None:
        Revision(self.expected_revision, MAX_INT32)
        object.__setattr__(self, "reason", AuditReason(self.reason).value)


class BoardMediaModule(Protocol):
    async def upload(
        self,
        user_id: int,
        board_id: UUID,
        slot: BoardMediaSlot,
        form: BoardMediaChangeCommand,
        chunks: AsyncIterable[bytes],
    ) -> BoardMediaUpdateResult: ...
    async def remove(
        self, user_id: int, board_id: UUID, slot: BoardMediaSlot, form: BoardMediaChangeCommand
    ) -> BoardMediaUpdateResult: ...
    async def read(
        self, user_id: int | None, board_id: UUID, slot: BoardMediaSlot, asset_id: UUID
    ) -> bytes: ...
