from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_membership.interface import (
    BoardMemberInviteCommand,
    BoardMembershipModule,
    BoardMemberUpdateResult,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    target_user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardMemberUpdateResult


class InviteMember(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardMemberInviteCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            user_id=data.target_user_id,
        )
        return Output(await self._module.invite(data.user_id, data.board_id, command))
