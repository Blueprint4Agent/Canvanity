from typing import Protocol
from uuid import UUID

from app.common.domain.community.board import BoardSubscriptionResponse


class BoardSubscriptionModule(Protocol):
    async def get(self, user_id: int, board_id: UUID) -> BoardSubscriptionResponse: ...
    async def set(
        self, user_id: int, board_id: UUID, *, subscribed: bool
    ) -> BoardSubscriptionResponse: ...
