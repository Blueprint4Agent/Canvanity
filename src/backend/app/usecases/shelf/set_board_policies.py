from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import BoardPoliciesForm, BoardPoliciesResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.shelf.interface import ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardPoliciesForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardPoliciesResponse


class SetBoardPolicies(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.set_board_policies(data.user_id, data.board_id, data.form))
