from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from pydantic import AfterValidator, ConfigDict, Field, field_validator, model_validator

from app.common.community_errors import BoardErrorCode, ShelfErrorCode
from app.common.domain.community.board_fields import (
    MAX_BOARD_SHELVES,
    MAX_SHELF_ICON_LENGTH,
    SHELF_FIELDS,
    normalize_slug,
)
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import (
    AuditReason,
    BoardName,
    BoardRevision,
    BoardTextForm,
    Description,
    Slug,
    patch_schema,
)
from app.routers.common.responses import ResponseModel, ShelfSummary
from app.routers.common.types import BoardPolicyActions, ShelfPolicyActions
from app.usecases.shelf.board_policies import BoardPolicies, Input as BoardPoliciesInput
from app.usecases.shelf.change_shelf import ChangeShelf, Input as ChangeShelfInput
from app.usecases.shelf.create_shelf import CreateShelf, Input as CreateShelfInput
from app.usecases.shelf.delete_shelf import DeleteShelf, Input as DeleteShelfInput
from app.usecases.shelf.get_shelf import GetShelf, Input as GetShelfInput
from app.usecases.shelf.list_shelves import Input as ListShelvesInput, ListShelves
from app.usecases.shelf.reorder_shelves import Input as ReorderShelvesInput, ReorderShelves
from app.usecases.shelf.set_board_policies import Input as SetBoardPoliciesInput, SetBoardPolicies
from app.usecases.shelf.set_shelf_policies import Input as SetShelfPoliciesInput, SetShelfPolicies
from app.usecases.shelf.shelf_policies import Input as ShelfPoliciesInput, ShelfPolicies

ShelfSlug = Annotated[Slug, AfterValidator(lambda value: normalize_slug(value, board=False))]


ShelfIcon = Annotated[str, Field(min_length=1, max_length=MAX_SHELF_ICON_LENGTH)]


class ShelfDetail(ShelfSummary):
    board_id: UUID
    is_visible: bool


class ShelfResponse(ResponseModel):
    shelf: ShelfDetail
    board_revision: int


class ShelvesResponse(ResponseModel):
    items: list[ShelfDetail]
    board_revision: int


class PolicyChangeForm(BoardTextForm):
    expected_revision: BoardRevision
    reason: AuditReason


class BoardPoliciesForm(PolicyChangeForm):
    actions: BoardPolicyActions


class ShelfPoliciesForm(PolicyChangeForm):
    actions: ShelfPolicyActions


class BoardPoliciesResponse(ResponseModel):
    board_id: UUID
    actions: BoardPolicyActions
    board_revision: int


class ShelfPoliciesResponse(ResponseModel):
    board_id: UUID
    shelf_id: UUID
    actions: ShelfPolicyActions
    effective_actions: BoardPolicyActions
    board_revision: int


class ShelfCreateForm(PolicyChangeForm):
    name: BoardName
    slug: ShelfSlug
    description: Description = ""
    icon: ShelfIcon = "messages-square"
    purpose: Literal["general", "notice"] = "general"
    classification: Literal["manual"] = "manual"
    is_visible: bool = Field(default=True, strict=True)


class ShelfOrderForm(PolicyChangeForm):
    shelf_ids: list[UUID] = Field(min_length=1, max_length=MAX_BOARD_SHELVES)

    @field_validator("shelf_ids")
    @classmethod
    def unique_shelves(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Provide each shelf exactly once.")
        return value


class ShelfPatchForm(PolicyChangeForm):
    model_config = ConfigDict(json_schema_extra=lambda schema: patch_schema(schema, SHELF_FIELDS))
    name: BoardName = None
    slug: ShelfSlug = None
    description: Description = None
    icon: ShelfIcon = None
    purpose: Literal["general", "notice"] = None
    classification: Literal["manual"] = None
    is_visible: bool = Field(default=None, strict=True)

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set.intersection(SHELF_FIELDS):
            raise ValueError("Provide at least one shelf field to change.")
        return self


router = APIRouter(dependencies=[Depends(private_no_store)])


BOARD_CODES = (BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE)
READ_ERRORS = error_responses(*BOARD_CODES, ShelfErrorCode.NOT_FOUND)
WRITE_CODES = (*BOARD_CODES, BoardErrorCode.CONFLICT, ShelfErrorCode.NOT_FOUND)


@router.get(
    "/boards/{board_id}/shelves",
    response_model=ShelvesResponse,
    openapi_extra={"security": [{}]},
    responses=READ_ERRORS,
)
@inject
async def list_shelves(
    board_id: UUID,
    manage: bool = False,
    *,
    user: OptionalTokenUser,
    operation: ListShelves,
) -> ShelvesResponse:
    output = await operation.execute(
        ListShelvesInput(user.id if user else None, board_id, manage=manage)
    )
    return ShelvesResponse.model_validate(output.value)


@router.get(
    "/shelves/{shelf_id}",
    response_model=ShelfResponse,
    openapi_extra={"security": [{}]},
    responses=READ_ERRORS,
)
@inject
async def get_shelf(
    shelf_id: UUID,
    *,
    user: OptionalTokenUser,
    operation: GetShelf,
) -> ShelfResponse:
    output = await operation.execute(GetShelfInput(user.id if user else None, shelf_id))
    return ShelfResponse.model_validate(output.value)


@router.post(
    "/boards/{board_id}/shelves",
    response_model=ShelfResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        *WRITE_CODES, ShelfErrorCode.SLUG_TAKEN, ShelfErrorCode.LIMIT_REACHED
    ),
)
@inject
async def create_shelf(
    board_id: UUID,
    form: ShelfCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateShelf,
) -> ShelfResponse:
    result = (
        await operation.execute(
            CreateShelfInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                name=form.name,
                slug=form.slug,
                description=form.description,
                icon=form.icon,
                purpose=form.purpose,
                classification=form.classification,
                is_visible=form.is_visible,
            )
        )
    ).value
    response.headers["Location"] = f"/api/v1/shelves/{result.shelf.id}"
    return ShelfResponse.model_validate(result)


@router.patch(
    "/shelves/{shelf_id}",
    response_model=ShelfResponse,
    responses=error_responses(*WRITE_CODES, ShelfErrorCode.SLUG_TAKEN),
)
@inject
async def change_shelf(
    shelf_id: UUID,
    form: ShelfPatchForm,
    *,
    user: SessionUser,
    operation: ChangeShelf,
) -> ShelfResponse:
    output = await operation.execute(
        ChangeShelfInput(
            user.id,
            shelf_id,
            expected_revision=form.expected_revision,
            reason=form.reason,
            name=form.name,
            slug=form.slug,
            description=form.description,
            icon=form.icon,
            purpose=form.purpose,
            classification=form.classification,
            is_visible=form.is_visible,
        )
    )
    return ShelfResponse.model_validate(output.value)


@router.delete(
    "/shelves/{shelf_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(*WRITE_CODES, ShelfErrorCode.PROTECTED, ShelfErrorCode.NOT_EMPTY),
)
@inject
async def delete_shelf(
    shelf_id: UUID,
    form: PolicyChangeForm,
    response: Response,
    *,
    user: SessionUser,
    operation: DeleteShelf,
) -> None:
    revision = (
        await operation.execute(
            DeleteShelfInput(
                user.id,
                shelf_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
            )
        )
    ).value
    response.headers["X-Board-Revision"] = str(revision)


@router.patch(
    "/boards/{board_id}/shelves/order",
    response_model=ShelvesResponse,
    responses=error_responses(*WRITE_CODES, ShelfErrorCode.INVALID_ORDER),
)
@inject
async def reorder_shelves(
    board_id: UUID,
    form: ShelfOrderForm,
    *,
    user: SessionUser,
    operation: ReorderShelves,
) -> ShelvesResponse:
    output = await operation.execute(
        ReorderShelvesInput(
            user.id,
            board_id,
            expected_revision=form.expected_revision,
            reason=form.reason,
            shelf_ids=form.shelf_ids,
        )
    )
    return ShelvesResponse.model_validate(output.value)


@router.get(
    "/boards/{board_id}/policies", response_model=BoardPoliciesResponse, responses=READ_ERRORS
)
@inject
async def board_policies(
    board_id: UUID,
    *,
    user: SessionUser,
    operation: BoardPolicies,
) -> BoardPoliciesResponse:
    output = await operation.execute(BoardPoliciesInput(user.id, board_id))
    return BoardPoliciesResponse.model_validate(output.value)


@router.put(
    "/boards/{board_id}/policies",
    response_model=BoardPoliciesResponse,
    responses=error_responses(*WRITE_CODES, BoardErrorCode.INVALID_GRADE),
)
@inject
async def set_board_policies(
    board_id: UUID,
    form: BoardPoliciesForm,
    *,
    user: SessionUser,
    operation: SetBoardPolicies,
) -> BoardPoliciesResponse:
    output = await operation.execute(
        SetBoardPoliciesInput(
            user.id,
            board_id,
            expected_revision=form.expected_revision,
            reason=form.reason,
            actions=form.actions.to_domain(),
        )
    )
    return BoardPoliciesResponse.model_validate(output.value)


@router.get(
    "/shelves/{shelf_id}/policies", response_model=ShelfPoliciesResponse, responses=READ_ERRORS
)
@inject
async def shelf_policies(
    shelf_id: UUID,
    *,
    user: SessionUser,
    operation: ShelfPolicies,
) -> ShelfPoliciesResponse:
    output = await operation.execute(ShelfPoliciesInput(user.id, shelf_id))
    return ShelfPoliciesResponse.model_validate(output.value)


@router.put(
    "/shelves/{shelf_id}/policies",
    response_model=ShelfPoliciesResponse,
    responses=error_responses(
        *WRITE_CODES, BoardErrorCode.INVALID_GRADE, ShelfErrorCode.INVALID_POLICY
    ),
)
@inject
async def set_shelf_policies(
    shelf_id: UUID,
    form: ShelfPoliciesForm,
    *,
    user: SessionUser,
    operation: SetShelfPolicies,
) -> ShelfPoliciesResponse:
    output = await operation.execute(
        SetShelfPoliciesInput(
            user.id,
            shelf_id,
            expected_revision=form.expected_revision,
            reason=form.reason,
            actions=form.actions.to_domain(),
        )
    )
    return ShelfPoliciesResponse.model_validate(output.value)
