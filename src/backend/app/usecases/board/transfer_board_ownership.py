from dataclasses import dataclass
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import (
    BoardModule,
    BoardOwnershipTransferCommand,
    BoardOwnershipTransferResult,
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
    value: BoardOwnershipTransferResult


class TransferBoardOwnership(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardOwnershipTransferCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            target_user_id=data.target_user_id,
        )
        return Output(await self._module.transfer_ownership(data.user_id, data.board_id, command))
