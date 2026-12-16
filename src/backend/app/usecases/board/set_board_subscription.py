from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import BoardSubscriptionResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_subscription.interface import BoardSubscriptionModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    subscribed: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardSubscriptionResponse


class SetBoardSubscription(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardSubscriptionModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._module.set(data.user_id, data.board_id, subscribed=data.subscribed)
        )
