from typing import Protocol

from app.common.domain.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)


class TagModule(Protocol):
    async def search(self, query: TagSearchQuery) -> TagCatalogResponse: ...
    async def create(self, user_id: int, form: TagCreateForm) -> TagCreationResult: ...
