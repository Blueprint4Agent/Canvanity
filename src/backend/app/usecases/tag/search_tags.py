from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.tag.interface import TagCatalogResult, TagModule, TagSearchQuery


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    q: str = ""
    limit: int = 20


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: TagCatalogResult


class SearchTags(BaseUseCase[Input, Output]):
    def __init__(self, module: TagModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        query = TagSearchQuery(q=data.q, limit=data.limit)
        return Output(await self._module.search(query))
