from typing import Annotated

from fastapi import APIRouter
from pydantic import Field, field_validator, model_validator

from app.common.community_errors import AuthErrorCode
from app.common.domain.community import interest
from app.http.dependencies.authentication import AdminUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import InterestSlug, RequestModel
from app.routers.common.responses import ResponseModel
from app.usecases.interest.catalog_interests import CatalogInterests, Input as CatalogInterestsInput
from app.usecases.interest.create_interest import CreateInterest, Input as CreateInterestInput
from app.usecases.interest.list_admin_interests import (
    Input as ListAdminInterestsInput,
    ListAdminInterests,
)
from app.usecases.interest.update_interest import Input as UpdateInterestInput, UpdateInterest


class InterestResponse(ResponseModel):
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = Field(default_factory=list)


class InterestCatalogResponse(ResponseModel):
    items: list[InterestResponse]


InterestName = Annotated[str, Field(min_length=1, max_length=interest.MAX_INTEREST_NAME_LENGTH)]


InterestSortOrder = Annotated[int, Field(ge=0, le=interest.MAX_INTEREST_SORT_ORDER)]


InterestAliases = Annotated[list[str], Field(max_length=interest.MAX_INTEREST_ALIASES)]


class InterestCreateForm(RequestModel):
    sort_order: InterestSortOrder = 1000
    id: InterestSlug
    name_ko: InterestName
    name_en: InterestName
    aliases: InterestAliases = Field(default_factory=list)

    @field_validator("name_ko", "name_en")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return interest.strip_name(value)

    @field_validator("aliases")
    @classmethod
    def validate_aliases(cls, value: list[str]) -> list[str]:
        return interest.normalize_aliases(value)


class InterestUpdateForm(RequestModel):
    sort_order: InterestSortOrder | None = None
    name_ko: InterestName | None = None
    name_en: InterestName | None = None
    aliases: InterestAliases | None = None
    active: bool | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Provide non-null fields to update.")
        if self.name_ko is not None:
            self.name_ko = interest.strip_name(self.name_ko)
        if self.name_en is not None:
            self.name_en = interest.strip_name(self.name_en)
        if self.aliases is not None:
            self.aliases = interest.normalize_aliases(self.aliases)
        return self


class InterestAdminResponse(InterestResponse):
    sort_order: int = 1000
    active: bool


InterestAdminList = list[InterestAdminResponse]


router = APIRouter()


@router.get("", response_model=InterestCatalogResponse)
@inject
async def catalog(*, operation: CatalogInterests) -> InterestCatalogResponse:
    output = await operation.execute(CatalogInterestsInput())
    return InterestCatalogResponse.model_validate(output.value)


@router.get(
    "/admin",
    response_model=InterestAdminList,
    responses=error_responses(AuthErrorCode.INSUFFICIENT_ROLE),
)
@inject
async def list_admin(*, _user: AdminUser, operation: ListAdminInterests) -> InterestAdminList:
    output = await operation.execute(ListAdminInterestsInput())
    return [InterestAdminResponse.model_validate(item) for item in output.value]


@router.post(
    "/admin",
    response_model=InterestAdminResponse,
    status_code=201,
    responses=error_responses(
        AuthErrorCode.INSUFFICIENT_ROLE, AuthErrorCode.INTEREST_ALREADY_EXISTS
    ),
)
@inject
async def create(
    form: InterestCreateForm,
    *,
    _user: AdminUser,
    operation: CreateInterest,
) -> InterestAdminResponse:
    output = await operation.execute(
        CreateInterestInput(
            id=form.id,
            name_ko=form.name_ko,
            name_en=form.name_en,
            aliases=form.aliases,
            sort_order=form.sort_order,
        )
    )
    return InterestAdminResponse.model_validate(output.value)


@router.patch(
    "/admin/{interest_id}",
    response_model=InterestAdminResponse,
    responses=error_responses(
        AuthErrorCode.INSUFFICIENT_ROLE,
        AuthErrorCode.INTEREST_ALREADY_EXISTS,
        AuthErrorCode.INTEREST_NOT_FOUND,
    ),
)
@inject
async def update(
    interest_id: str,
    form: InterestUpdateForm,
    *,
    _user: AdminUser,
    operation: UpdateInterest,
) -> InterestAdminResponse:
    output = await operation.execute(
        UpdateInterestInput(
            interest_id,
            sort_order=form.sort_order,
            name_ko=form.name_ko,
            name_en=form.name_en,
            aliases=form.aliases,
            active=form.active,
        )
    )
    return InterestAdminResponse.model_validate(output.value)
