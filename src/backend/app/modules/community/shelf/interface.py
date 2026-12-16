from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.common.domain.community.board_policy import BoardPolicyActions, ShelfPolicyActions
from app.modules.community.common.interface import (
    BoardPoliciesCommand,
    PolicyChangeCommand,
    ShelfCreateCommand,
    ShelfOrderCommand,
    ShelfPatchCommand,
    ShelfPoliciesCommand,
    ShelfSummary,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfDetail(ShelfSummary):
    board_id: UUID
    is_visible: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfResult:
    shelf: ShelfDetail
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelvesResult:
    items: list[ShelfDetail]
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPoliciesResult:
    board_id: UUID
    actions: BoardPolicyActions
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPoliciesResult:
    board_id: UUID
    shelf_id: UUID
    actions: ShelfPolicyActions
    effective_actions: BoardPolicyActions
    board_revision: int


class ShelfModule(Protocol):
    async def list(
        self, user_id: int | None, board_id: UUID, *, manage: bool = False
    ) -> ShelvesResult: ...
    async def get(self, user_id: int | None, shelf_id: UUID) -> ShelfResult: ...
    async def create(
        self, user_id: int, board_id: UUID, form: ShelfCreateCommand
    ) -> ShelfResult: ...
    async def change(
        self, user_id: int, shelf_id: UUID, form: ShelfPatchCommand
    ) -> ShelfResult: ...
    async def reorder(
        self, user_id: int, board_id: UUID, form: ShelfOrderCommand
    ) -> ShelvesResult: ...
    async def delete(self, user_id: int, shelf_id: UUID, form: PolicyChangeCommand) -> int: ...
    async def board_policies(self, user_id: int, board_id: UUID) -> BoardPoliciesResult: ...
    async def set_board_policies(
        self, user_id: int, board_id: UUID, form: BoardPoliciesCommand
    ) -> BoardPoliciesResult: ...
    async def shelf_policies(self, user_id: int, shelf_id: UUID) -> ShelfPoliciesResult: ...
    async def set_shelf_policies(
        self, user_id: int, shelf_id: UUID, form: ShelfPoliciesCommand
    ) -> ShelfPoliciesResult: ...
