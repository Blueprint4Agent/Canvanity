from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.interest.interface import (
    InterestAdminResult,
    InterestModule,
    InterestUpdateCommand,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    slug: str
    sort_order: int | None = None
    name_ko: str | None = None
    name_en: str | None = None
    aliases: list[str] | None = None
    active: bool | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: InterestAdminResult


class UpdateInterest(BaseUseCase[Input, Output]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = InterestUpdateCommand(
            sort_order=data.sort_order,
            name_ko=data.name_ko,
            name_en=data.name_en,
            aliases=data.aliases,
            active=data.active,
        )
        return Output(await self._module.update(data.slug, form))
