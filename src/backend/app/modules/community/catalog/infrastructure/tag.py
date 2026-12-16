from app.common.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)
from app.modules.community.catalog.interface import TagModule
from app.modules.community.common.repository import TagRepository


class TagModuleImpl(TagModule):
    def __init__(self, repository: TagRepository):
        self.repository = repository

    async def search(self, query: TagSearchQuery) -> TagCatalogResponse:
        return await self.repository.search(query)

    async def create(self, user_id: int, form: TagCreateForm) -> TagCreationResult:
        return await self.repository.get_or_create(user_id, form)
