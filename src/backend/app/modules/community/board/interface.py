from typing import Protocol
from uuid import UUID

from app.common.domain.community.board import (
    BoardCreateForm,
    BoardDeleteForm,
    BoardOwnershipTransferForm,
    BoardOwnershipTransferResponse,
    BoardPageResponse,
    BoardSettingsPatchForm,
    BoardSummary,
    BoardUpdateResponse,
)
from app.common.domain.community.board_home import BoardHomeResponse


class BoardModule(Protocol):
    async def create(self, user_id: int, form: BoardCreateForm) -> BoardSummary: ...
    async def update(
        self, user_id: int, board_id: UUID, form: BoardSettingsPatchForm
    ) -> BoardUpdateResponse: ...
    async def list(
        self,
        user_id: int | None,
        *,
        limit: int,
        cursor: str | None,
        q: str,
        interest_id: str | None,
        mine: bool,
    ) -> BoardPageResponse: ...
    async def home(
        self, user_id: int | None, *, board_id: UUID | None = None, slug: str | None = None
    ) -> BoardHomeResponse: ...
    async def transfer_ownership(
        self, user_id: int, board_id: UUID, form: BoardOwnershipTransferForm
    ) -> BoardOwnershipTransferResponse: ...
    async def delete_board(self, user_id: int, board_id: UUID, form: BoardDeleteForm) -> None: ...
