from dataclasses import dataclass

from app.common.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.catalog.interface import InterestModule

from .result import Result


@dataclass(frozen=True, slots=True)
class CatalogInterestsInput(BaseInput):
    pass


class CatalogInterests(BaseUseCase[CatalogInterestsInput, Result[InterestCatalogResponse]]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: CatalogInterestsInput) -> Result[InterestCatalogResponse]:
        return Result(await self._module.catalog())


@dataclass(frozen=True, slots=True)
class ListAdminInterestsInput(BaseInput):
    pass


class ListAdminInterests(BaseUseCase[ListAdminInterestsInput, Result[list[InterestAdminResponse]]]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: ListAdminInterestsInput) -> Result[list[InterestAdminResponse]]:
        return Result(await self._module.list_admin())


@dataclass(frozen=True, slots=True)
class CreateInterestInput(BaseInput):
    form: InterestCreateForm


class CreateInterest(BaseUseCase[CreateInterestInput, Result[InterestAdminResponse]]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: CreateInterestInput) -> Result[InterestAdminResponse]:
        return Result(await self._module.create(data.form))


@dataclass(frozen=True, slots=True)
class UpdateInterestInput(BaseInput):
    slug: str
    form: InterestUpdateForm


class UpdateInterest(BaseUseCase[UpdateInterestInput, Result[InterestAdminResponse]]):
    def __init__(self, module: InterestModule):
        self._module = module

    async def execute(self, data: UpdateInterestInput) -> Result[InterestAdminResponse]:
        return Result(await self._module.update(data.slug, data.form))
