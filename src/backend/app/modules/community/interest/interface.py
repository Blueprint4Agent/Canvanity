from typing import Protocol

from app.common.domain.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)


class InterestModule(Protocol):
    async def catalog(self) -> InterestCatalogResponse: ...
    async def create(self, form: InterestCreateForm) -> InterestAdminResponse: ...
    async def update(self, slug: str, form: InterestUpdateForm) -> InterestAdminResponse: ...
    async def list_admin(self) -> list[InterestAdminResponse]: ...
