from app.common.community_errors import AuthErrorCode
from app.modules.community.common.exceptions import AuthException
from app.modules.community.interest.interface import (
    InterestAdminResult,
    InterestCatalogResult,
    InterestCreateCommand,
    InterestUpdateCommand,
)

from .interface import InterestModule
from .repository import InterestRepository


class InterestModuleImpl(InterestModule):
    def __init__(self, repository: InterestRepository) -> None:
        self._repository = repository

    async def catalog(self) -> InterestCatalogResult:
        return await self._repository.list_active()

    async def create(self, form: InterestCreateCommand) -> InterestAdminResult:
        return await self._repository.create(form)

    async def update(self, slug: str, form: InterestUpdateCommand) -> InterestAdminResult:
        item = await self._repository.update(slug, form)
        if item is None:
            raise AuthException(code=AuthErrorCode.INTEREST_NOT_FOUND)
        return item

    async def list_admin(self) -> list[InterestAdminResult]:
        return await self._repository.list_admin()
