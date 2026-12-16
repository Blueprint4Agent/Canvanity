from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_home import BoardHomeResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    board_id: UUID | None = None
    slug: str | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardHomeResponse


class GetBoardHome(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.home(data.user_id, board_id=data.board_id, slug=data.slug))
