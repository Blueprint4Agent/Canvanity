from typing import Protocol
from uuid import UUID

from app.common.domain.community.board import (
    BoardAuditPageResponse,
    BoardAuditQuery,
    BoardMemberInviteForm,
    BoardMemberListResponse,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardMemberUpdateResponse,
    MembershipSummary,
)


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
