from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_policy import BoardMemberRole, BoardMemberStatus
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_membership.interface import (
    BoardMemberListResult,
    BoardMembershipModule,
)
from app.modules.community.common.interface import BoardMembersQuery


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    limit: int = 20
    cursor: str | None = None
    q: str = ""
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardMemberListResult


class Members(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        query = BoardMembersQuery(
            limit=data.limit,
            cursor=data.cursor,
            q=data.q,
            role=data.role,
            status=data.status,
        )
        return Output(await self._module.members(data.user_id, data.board_id, query))
