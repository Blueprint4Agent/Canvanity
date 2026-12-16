from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_membership.interface import (
    BoardAuditPageResult,
    BoardMembershipModule,
)
from app.modules.community.common.interface import BoardAuditQuery


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    since: datetime
    until: datetime
    limit: int = 20
    cursor: str | None = None
    target_user_id: int | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardAuditPageResult


class MemberAudit(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        query = BoardAuditQuery(
            since=data.since,
            until=data.until,
            limit=data.limit,
            cursor=data.cursor,
            target_user_id=data.target_user_id,
        )
        return Output(await self._module.member_audit(data.user_id, data.board_id, query))
