from typing import Protocol

from app.modules.community.tag.interface import (
    TagCatalogResult,
    TagCreateCommand,
    TagCreationResult,
    TagSearchQuery,
)


class TagRepository(Protocol):
    async def search(self, query: TagSearchQuery) -> TagCatalogResult: ...
    async def get_or_create(self, user_id: int, form: TagCreateCommand) -> TagCreationResult: ...
