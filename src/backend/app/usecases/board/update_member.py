from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import BoardMemberPatchForm, BoardMemberUpdateResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_membership.interface import BoardMembershipModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    target_user_id: int
    form: BoardMemberPatchForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardMemberUpdateResponse


class UpdateMember(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.change_member(
                data.user_id, data.board_id, data.target_user_id, data.form
            )
        )
