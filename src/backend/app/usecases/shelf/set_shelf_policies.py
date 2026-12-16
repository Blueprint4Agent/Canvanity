from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_policy import ShelfPolicyActions
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.common.interface import ShelfPoliciesCommand
from app.modules.community.shelf.interface import ShelfModule, ShelfPoliciesResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    shelf_id: UUID
    expected_revision: int
    reason: str
    actions: ShelfPolicyActions


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelfPoliciesResult


class SetShelfPolicies(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = ShelfPoliciesCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            actions=data.actions,
        )
        return Output(await self._module.set_shelf_policies(data.user_id, data.shelf_id, command))
