from app.common.community.errors import AuthErrorCode, AuthException
from app.common.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)
from app.modules.community.catalog.interface import InterestModule
from app.modules.community.common.repository import InterestRepository


class InterestModuleImpl(InterestModule):
    def __init__(self, repository: InterestRepository) -> None:
        self.repository = repository

    async def catalog(self) -> InterestCatalogResponse:
        return await self.repository.list_active()

    async def create(self, form: InterestCreateForm) -> InterestAdminResponse:
        return await self.repository.create(form)

    async def update(self, slug: str, form: InterestUpdateForm) -> InterestAdminResponse:
        item = await self.repository.update(slug, form)
        if item is None:
            raise AuthException(code=AuthErrorCode.INTEREST_NOT_FOUND)
        return item

    async def list_admin(self) -> list[InterestAdminResponse]:
        return await self.repository.list_admin()
