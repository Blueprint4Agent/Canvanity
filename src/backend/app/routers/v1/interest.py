from fastapi import APIRouter

from app.common.community.errors import AuthErrorCode
from app.common.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)
from app.http.dependencies.authentication import AdminUser
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.interest.catalog_interests import CatalogInterests, Input as CatalogInterestsInput
from app.usecases.interest.create_interest import CreateInterest, Input as CreateInterestInput
from app.usecases.interest.list_admin_interests import (
    Input as ListAdminInterestsInput,
    ListAdminInterests,
)
from app.usecases.interest.update_interest import Input as UpdateInterestInput, UpdateInterest

router = APIRouter()


@router.get("", response_model=InterestCatalogResponse)
@inject
async def catalog(*, operation: CatalogInterests) -> InterestCatalogResponse:
    return (await operation.execute(CatalogInterestsInput())).value


@router.get(
    "/admin",
    response_model=list[InterestAdminResponse],
    responses=error_responses(AuthErrorCode.INSUFFICIENT_ROLE),
)
@inject
async def list_admin(
    *, _user: AdminUser, operation: ListAdminInterests
) -> list[InterestAdminResponse]:
    return (await operation.execute(ListAdminInterestsInput())).value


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
    return (await operation.execute(CreateInterestInput(form))).value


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
    return (await operation.execute(UpdateInterestInput(interest_id, form))).value
