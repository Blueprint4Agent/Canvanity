from typing import Protocol

from app.common.domain.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)


class TagRepository(Protocol):
    async def search(self, query: TagSearchQuery) -> TagCatalogResponse: ...
    async def get_or_create(self, user_id: int, form: TagCreateForm) -> TagCreationResult: ...
