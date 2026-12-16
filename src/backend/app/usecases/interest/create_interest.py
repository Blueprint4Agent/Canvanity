from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.interest.interface import (
    InterestAdminResult,
    InterestCreateCommand,
    InterestModule,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = field(default_factory=list)
    sort_order: int = 1000


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: InterestAdminResult


class CreateInterest(BaseUseCase[Input, Output]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = InterestCreateCommand(
            id=data.id,
            name_ko=data.name_ko,
            name_en=data.name_en,
            aliases=data.aliases,
            sort_order=data.sort_order,
        )
        return Output(await self._module.create(form))
