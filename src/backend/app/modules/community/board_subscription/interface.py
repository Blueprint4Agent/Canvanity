from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardSubscriptionResult:
    subscribed: bool


class BoardSubscriptionModule(Protocol):
    async def get(self, user_id: int, board_id: UUID) -> BoardSubscriptionResult: ...
    async def set(
        self, user_id: int, board_id: UUID, *, subscribed: bool
    ) -> BoardSubscriptionResult: ...
