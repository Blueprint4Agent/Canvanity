from typing import Protocol
from uuid import UUID

from app.common.community.board import (
    BoardAuditPageResponse,
    BoardAuditQuery,
    BoardCreateForm,
    BoardDeleteForm,
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardGradeResponse,
    BoardGradesResponse,
    BoardMemberInviteForm,
    BoardMemberListResponse,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardMemberUpdateResponse,
    BoardOwnershipTransferForm,
    BoardOwnershipTransferResponse,
    BoardPageResponse,
    BoardPoliciesForm,
    BoardPoliciesResponse,
    BoardSettingsPatchForm,
    BoardSubscriptionResponse,
    BoardSummary,
    BoardUpdateResponse,
    MembershipSummary,
    PolicyChangeForm,
    ShelfCreateForm,
    ShelfOrderForm,
    ShelfPatchForm,
    ShelfPoliciesForm,
    ShelfPoliciesResponse,
    ShelfResponse,
    ShelvesResponse,
)
from app.common.community.board_home import (
    BoardHomeResponse,
)
from app.common.community.board_layout import (
    BoardLayoutResponse,
    BoardLayoutSaveForm,
)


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


class BoardSubscriptionModule(Protocol):
    async def get(self, user_id: int, board_id: UUID) -> BoardSubscriptionResponse: ...
    async def set(
        self, user_id: int, board_id: UUID, *, subscribed: bool
    ) -> BoardSubscriptionResponse: ...


class BoardLayoutModule(Protocol):
    async def get(self, user_id: int, board_id: UUID) -> BoardLayoutResponse: ...
    async def save(
        self, user_id: int, board_id: UUID, form: BoardLayoutSaveForm
    ) -> BoardLayoutResponse: ...


class BoardMembershipModule(Protocol):
    async def join(self, user_id: int, board_id: UUID) -> MembershipSummary: ...
    async def leave(self, user_id: int, board_id: UUID) -> None: ...
    async def invite(
        self, user_id: int, board_id: UUID, form: BoardMemberInviteForm
    ) -> BoardMemberUpdateResponse: ...
    async def members(
        self, user_id: int, board_id: UUID, query: BoardMembersQuery
    ) -> BoardMemberListResponse: ...
    async def change_member(
        self, user_id: int, board_id: UUID, target_user_id: int, form: BoardMemberPatchForm
    ) -> BoardMemberUpdateResponse: ...
    async def member_audit(
        self, user_id: int, board_id: UUID, query: BoardAuditQuery
    ) -> BoardAuditPageResponse: ...


class BoardGradeModule(Protocol):
    async def list(self, user_id: int | None, board_id: UUID) -> BoardGradesResponse: ...
    async def create(
        self, user_id: int, board_id: UUID, form: BoardGradeCreateForm
    ) -> BoardGradeResponse: ...
    async def change(
        self, user_id: int, board_id: UUID, grade_id: UUID, form: BoardGradePatchForm
    ) -> BoardGradeResponse: ...
    async def reorder(
        self, user_id: int, board_id: UUID, form: BoardGradeOrderForm
    ) -> BoardGradesResponse: ...
    async def delete(
        self, user_id: int, board_id: UUID, grade_id: UUID, form: BoardGradeDeleteForm
    ) -> BoardGradesResponse: ...
