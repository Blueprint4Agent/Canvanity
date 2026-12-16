from dataclasses import dataclass

from app.common.domain.community.interest import InterestAdminResponse, InterestUpdateForm
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.interest.interface import InterestModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    slug: str
    form: InterestUpdateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: InterestAdminResponse


class UpdateInterest(BaseUseCase[Input, Output]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.update(data.slug, data.form))
