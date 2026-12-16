from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board import ShelfPoliciesResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.shelf.interface import ShelfModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    shelf_id: UUID


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelfPoliciesResponse


class ShelfPolicies(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.shelf_policies(data.user_id, data.shelf_id))
