from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import (
    BoardOwnershipTransferForm,
    BoardOwnershipTransferResponse,
)
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardOwnershipTransferForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardOwnershipTransferResponse


class TransferBoardOwnership(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.transfer_ownership(data.user_id, data.board_id, data.form))
