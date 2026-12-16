from app.common.domain.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)

from .interface import TagModule
from .repository import TagRepository


class TagModuleImpl(TagModule):
    def __init__(self, repository: TagRepository):
        self._repository = repository

    async def search(self, query: TagSearchQuery) -> TagCatalogResponse:
        return await self._repository.search(query)

    async def create(self, user_id: int, form: TagCreateForm) -> TagCreationResult:
        return await self._repository.get_or_create(user_id, form)
