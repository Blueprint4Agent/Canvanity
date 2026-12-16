from dataclasses import dataclass

from app.common.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.catalog.interface import TagModule

from .result import Result


@dataclass(frozen=True, slots=True)
class SearchTagsInput(BaseInput):
    query: TagSearchQuery


class SearchTags(BaseUseCase[SearchTagsInput, Result[TagCatalogResponse]]):
    def __init__(self, module: TagModule):
        self._module = module

    async def execute(self, data: SearchTagsInput) -> Result[TagCatalogResponse]:
        return Result(await self._module.search(data.query))


@dataclass(frozen=True, slots=True)
class CreateTagInput(BaseInput):
    user_id: int
    form: TagCreateForm


class CreateTag(BaseUseCase[CreateTagInput, Result[TagCreationResult]]):
    def __init__(self, module: TagModule):
        self._module = module

    async def execute(self, data: CreateTagInput) -> Result[TagCreationResult]:
        return Result(await self._module.create(data.user_id, data.form))
