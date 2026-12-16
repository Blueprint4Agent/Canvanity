from app.common.community_errors import AuthErrorCode, AuthException
from app.common.domain.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)

from .interface import InterestModule
from .repository import InterestRepository


class InterestModuleImpl(InterestModule):
    def __init__(self, repository: InterestRepository) -> None:
        self._repository = repository

    async def catalog(self) -> InterestCatalogResponse:
        return await self._repository.list_active()

    async def create(self, form: InterestCreateForm) -> InterestAdminResponse:
        return await self._repository.create(form)

    async def update(self, slug: str, form: InterestUpdateForm) -> InterestAdminResponse:
        item = await self._repository.update(slug, form)
        if item is None:
            raise AuthException(code=AuthErrorCode.INTEREST_NOT_FOUND)
        return item

    async def list_admin(self) -> list[InterestAdminResponse]:
        return await self._repository.list_admin()
