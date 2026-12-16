from dataclasses import dataclass

from app.common.domain.community.interest import InterestAdminResponse, InterestCreateForm
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.interest.interface import InterestModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    form: InterestCreateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: InterestAdminResponse


class CreateInterest(BaseUseCase[Input, Output]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.create(data.form))
