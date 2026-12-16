from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_policy import BoardPolicyActions
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.common.interface import BoardPoliciesCommand
from app.modules.community.shelf.interface import BoardPoliciesResult, ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    actions: BoardPolicyActions


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardPoliciesResult


class SetBoardPolicies(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardPoliciesCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            actions=data.actions,
        )
        return Output(await self._module.set_board_policies(data.user_id, data.board_id, command))
