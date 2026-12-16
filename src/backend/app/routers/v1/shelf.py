from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.community_errors import BoardErrorCode, ShelfErrorCode
from app.common.domain.community.board_fields import (
    MAX_BOARD_SHELVES,
    MAX_SHELF_ICON_LENGTH,
    SHELF_FIELDS,
    normalize_slug,
)
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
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
from app.routers.common.responses import ShelfSummary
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


class ShelfResponse(BaseModel):
    shelf: ShelfDetail
    board_revision: int


class ShelvesResponse(BaseModel):
    items: list[ShelfDetail]
    board_revision: int


class PolicyChangeForm(BoardTextForm):
    expected_revision: BoardRevision
    reason: AuditReason


class BoardPoliciesForm(PolicyChangeForm):
    actions: BoardPolicyActions


class ShelfPoliciesForm(PolicyChangeForm):
    actions: ShelfPolicyActions


class BoardPoliciesResponse(BaseModel):
    board_id: UUID
    actions: BoardPolicyActions
    board_revision: int


class ShelfPoliciesResponse(BaseModel):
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


def _shelf_patch_schema(schema: dict) -> None:
    patch_schema(schema, SHELF_FIELDS)


class ShelfPatchForm(PolicyChangeForm):
    model_config = ConfigDict(json_schema_extra=_shelf_patch_schema)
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


router = APIRouter()


def _responses(*codes: ShelfErrorCode | BoardErrorCode, write: bool = False) -> dict:
    board_codes = [BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE]
    if write:
        board_codes.append(BoardErrorCode.CONFLICT)
    return error_responses(*board_codes, ShelfErrorCode.NOT_FOUND, *codes)


@router.get(
    "/boards/{board_id}/shelves",
    response_model=ShelvesResponse,
    openapi_extra={"security": [{}]},
    responses=_responses(),
)
@inject
async def list_shelves(
    board_id: UUID,
    response: Response,
    manage: bool = False,
    *,
    user: OptionalTokenUser,
    operation: ListShelves,
) -> ShelvesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ListShelvesInput(user.id if user else None, board_id, manage=manage)
        )
    ).value


@router.get(
    "/shelves/{shelf_id}",
    response_model=ShelfResponse,
    openapi_extra={"security": [{}]},
    responses=_responses(),
)
@inject
async def get_shelf(
    shelf_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: GetShelf,
) -> ShelfResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GetShelfInput(user.id if user else None, shelf_id))).value


@router.post(
    "/boards/{board_id}/shelves",
    response_model=ShelfResponse,
    status_code=status.HTTP_201_CREATED,
    responses=_responses(ShelfErrorCode.SLUG_TAKEN, ShelfErrorCode.LIMIT_REACHED, write=True),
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
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.patch(
    "/shelves/{shelf_id}",
    response_model=ShelfResponse,
    responses=_responses(ShelfErrorCode.SLUG_TAKEN, write=True),
)
@inject
async def change_shelf(
    shelf_id: UUID,
    form: ShelfPatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeShelf,
) -> ShelfResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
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
    ).value


@router.delete(
    "/shelves/{shelf_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_responses(ShelfErrorCode.PROTECTED, ShelfErrorCode.NOT_EMPTY, write=True),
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
    response.headers["Cache-Control"] = "private, no-store"


@router.patch(
    "/boards/{board_id}/shelves/order",
    response_model=ShelvesResponse,
    responses=_responses(ShelfErrorCode.INVALID_ORDER, write=True),
)
@inject
async def reorder_shelves(
    board_id: UUID,
    form: ShelfOrderForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ReorderShelves,
) -> ShelvesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ReorderShelvesInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                shelf_ids=form.shelf_ids,
            )
        )
    ).value


@router.get(
    "/boards/{board_id}/policies", response_model=BoardPoliciesResponse, responses=_responses()
)
@inject
async def board_policies(
    board_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: BoardPolicies,
) -> BoardPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(BoardPoliciesInput(user.id, board_id))).value


@router.put(
    "/boards/{board_id}/policies",
    response_model=BoardPoliciesResponse,
    responses=_responses(BoardErrorCode.INVALID_GRADE, write=True),
)
@inject
async def set_board_policies(
    board_id: UUID,
    form: BoardPoliciesForm,
    response: Response,
    *,
    user: SessionUser,
    operation: SetBoardPolicies,
) -> BoardPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            SetBoardPoliciesInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                actions=form.actions.to_domain(),
            )
        )
    ).value


@router.get(
    "/shelves/{shelf_id}/policies", response_model=ShelfPoliciesResponse, responses=_responses()
)
@inject
async def shelf_policies(
    shelf_id: UUID,
    response: Response,
    *,
    user: SessionUser,
    operation: ShelfPolicies,
) -> ShelfPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(ShelfPoliciesInput(user.id, shelf_id))).value


@router.put(
    "/shelves/{shelf_id}/policies",
    response_model=ShelfPoliciesResponse,
    responses=_responses(BoardErrorCode.INVALID_GRADE, ShelfErrorCode.INVALID_POLICY, write=True),
)
@inject
async def set_shelf_policies(
    shelf_id: UUID,
    form: ShelfPoliciesForm,
    response: Response,
    *,
    user: SessionUser,
    operation: SetShelfPolicies,
) -> ShelfPoliciesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            SetShelfPoliciesInput(
                user.id,
                shelf_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                actions=form.actions.to_domain(),
            )
        )
    ).value
