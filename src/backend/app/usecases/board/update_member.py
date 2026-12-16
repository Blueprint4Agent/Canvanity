from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_membership.interface import (
    BoardMembershipModule,
    BoardMemberUpdateResult,
)
from app.modules.community.common.interface import BoardMemberPatchCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    target_user_id: int
    expected_revision: int
    reason: str
    role: Literal["admin", "moderator", "member"] | None = None
    status: Literal["active", "suspended", "banned"] | None = None
    grade_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardMemberUpdateResult


class UpdateMember(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardMemberPatchCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            role=data.role,
            status=data.status,
            grade_id=data.grade_id,
        )
        return Output(
            await self._module.change_member(
                data.user_id, data.board_id, data.target_user_id, command
            )
        )
