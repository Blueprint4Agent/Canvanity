from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_feed.interface import CanvasFeedModule, CanvasFeedResult
from app.modules.community.common.interface import CanvasFeedQuery


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    scope: str
    limit: int = 20
    sort: Literal["latest"] = "latest"
    interest_id: str | None = None
    tag_id: UUID | None = None
    cursor: str | None = None
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    subscribed: bool = False


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasFeedResult


class ListCanvasFeed(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasFeedModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        query = CanvasFeedQuery(
            limit=data.limit,
            sort=data.sort,
            interest_id=data.interest_id,
            tag_id=data.tag_id,
            cursor=data.cursor,
            board_id=data.board_id,
            shelf_id=data.shelf_id,
        )
        return Output(
            await self._module.list(
                data.user_id, query, scope=data.scope, subscribed=data.subscribed
            )
        )
