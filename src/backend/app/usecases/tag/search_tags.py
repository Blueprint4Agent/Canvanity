from dataclasses import dataclass

from app.common.domain.community.tag import TagCatalogResponse, TagSearchQuery
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.tag.interface import TagModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    query: TagSearchQuery


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: TagCatalogResponse


class SearchTags(BaseUseCase[Input, Output]):
    def __init__(self, module: TagModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.search(data.query))
