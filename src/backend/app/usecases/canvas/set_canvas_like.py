from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.canvas import CanvasLikeResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_like.interface import CanvasLikeModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    canvas_id: UUID
    liked: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasLikeResponse


class SetCanvasLike(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasLikeModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.set(data.user_id, data.canvas_id, liked=data.liked))
