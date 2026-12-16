from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_layout import BoardLayoutResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_layout.interface import BoardLayoutModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardLayoutResponse


class GetLayout(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardLayoutModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.get(data.user_id, data.board_id))
