from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.interest.interface import InterestAdminResult, InterestModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: list[InterestAdminResult]


class ListAdminInterests(BaseUseCase[Input, Output]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.list_admin())
