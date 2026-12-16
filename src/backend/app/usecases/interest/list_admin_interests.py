from dataclasses import dataclass

from app.common.community.interest import InterestAdminResponse
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.catalog.interface import InterestModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: list[InterestAdminResponse]


class ListAdminInterests(BaseUseCase[Input, Output]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.list_admin())
