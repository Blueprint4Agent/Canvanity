from dataclasses import dataclass

from app.common.domain.community.canvas_feed import CanvasFeedQuery, CanvasFeedResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_feed.interface import CanvasFeedModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int | None
    query: CanvasFeedQuery
    scope: str
    subscribed: bool = False


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasFeedResponse


class ListCanvasFeed(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasFeedModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.list(
                data.user_id, data.query, scope=data.scope, subscribed=data.subscribed
            )
        )
