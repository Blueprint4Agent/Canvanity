from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_membership.interface import BoardMembershipModule
from app.modules.community.common.interface import MembershipSummary


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: MembershipSummary


class JoinBoard(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.join(data.user_id, data.board_id))
