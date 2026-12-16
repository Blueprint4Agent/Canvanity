from typing import Protocol

from app.modules.community.interest.interface import (
    InterestAdminResult,
    InterestCatalogResult,
    InterestCreateCommand,
    InterestUpdateCommand,
)


class InterestRepository(Protocol):
    async def list_active(self) -> InterestCatalogResult: ...
    async def create(self, form: InterestCreateCommand) -> InterestAdminResult: ...
    async def update(
        self, slug: str, form: InterestUpdateCommand
    ) -> InterestAdminResult | None: ...
    async def list_admin(self) -> list[InterestAdminResult]: ...
