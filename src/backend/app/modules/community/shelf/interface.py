from typing import Protocol
from uuid import UUID

from app.common.domain.community.board import (
    BoardPoliciesForm,
    BoardPoliciesResponse,
    PolicyChangeForm,
    ShelfCreateForm,
    ShelfOrderForm,
    ShelfPatchForm,
    ShelfPoliciesForm,
    ShelfPoliciesResponse,
    ShelfResponse,
    ShelvesResponse,
)


class ShelfModule(Protocol):
    async def list(
        self, user_id: int | None, board_id: UUID, *, manage: bool = False
    ) -> ShelvesResponse: ...
    async def get(self, user_id: int | None, shelf_id: UUID) -> ShelfResponse: ...
    async def create(
        self, user_id: int, board_id: UUID, form: ShelfCreateForm
    ) -> ShelfResponse: ...
    async def change(self, user_id: int, shelf_id: UUID, form: ShelfPatchForm) -> ShelfResponse: ...
    async def reorder(
        self, user_id: int, board_id: UUID, form: ShelfOrderForm
    ) -> ShelvesResponse: ...
    async def delete(self, user_id: int, shelf_id: UUID, form: PolicyChangeForm) -> int: ...
    async def board_policies(self, user_id: int, board_id: UUID) -> BoardPoliciesResponse: ...
    async def set_board_policies(
        self, user_id: int, board_id: UUID, form: BoardPoliciesForm
    ) -> BoardPoliciesResponse: ...
    async def shelf_policies(self, user_id: int, shelf_id: UUID) -> ShelfPoliciesResponse: ...
    async def set_shelf_policies(
        self, user_id: int, shelf_id: UUID, form: ShelfPoliciesForm
    ) -> ShelfPoliciesResponse: ...
