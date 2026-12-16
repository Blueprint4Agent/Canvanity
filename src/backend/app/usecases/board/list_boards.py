from dataclasses import dataclass

from app.common.domain.community.board import BoardPageResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    limit: int
    cursor: str | None
    q: str
    interest_id: str | None
    mine: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardPageResponse


class ListBoards(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.list(
                data.user_id,
                limit=data.limit,
                cursor=data.cursor,
                q=data.q,
                interest_id=data.interest_id,
                mine=data.mine,
            )
        )
