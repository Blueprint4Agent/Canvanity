from typing import Protocol

from app.common.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)
from app.common.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)


class InterestModule(Protocol):
    async def catalog(self) -> InterestCatalogResponse: ...
    async def create(self, form: InterestCreateForm) -> InterestAdminResponse: ...
    async def update(self, slug: str, form: InterestUpdateForm) -> InterestAdminResponse: ...
    async def list_admin(self) -> list[InterestAdminResponse]: ...


class TagModule(Protocol):
    async def search(self, query: TagSearchQuery) -> TagCatalogResponse: ...
    async def create(self, user_id: int, form: TagCreateForm) -> TagCreationResult: ...
