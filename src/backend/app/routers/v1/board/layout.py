from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import ConfigDict, Field, field_validator

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_layout_limits import MAX_BOARD_LAYOUT_REVISION
from app.common.domain.community.values import MAX_REASON_LENGTH
from app.http.dependencies.authentication import SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.dependencies.uploads import BoardLayoutRoute
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import AuditReason
from app.routers.common.responses import ResponseModel
from app.routers.common.types import LayoutModel
from app.usecases.board.get_layout import GetLayout, Input as GetLayoutInput
from app.usecases.board.save_layout import Input as SaveLayoutInput, SaveLayout


class BoardLayoutSaveForm(LayoutModel):
    expected_revision: int = Field(strict=True, ge=0, le=MAX_BOARD_LAYOUT_REVISION)
    document: BoardLayoutDocument
    reason: AuditReason

    @field_validator("reason", mode="before")
    @classmethod
    def limit_raw_reason(cls, value: object) -> object:
        # 레이아웃은 공백을 제거하기 전에도 길이 제한을 적용한다.
        if isinstance(value, str) and len(value) > MAX_REASON_LENGTH:
            raise ValueError("Layout audit reason is too long.")
        return value


class BoardLayoutResponse(ResponseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    board_id: UUID
    document: BoardLayoutDocument
    layout_revision: int = Field(ge=0, le=MAX_BOARD_LAYOUT_REVISION)


router = APIRouter(dependencies=[Depends(private_no_store)])

layout_router = APIRouter(route_class=BoardLayoutRoute)

LAYOUT_ERRORS = error_responses(
    BoardErrorCode.NOT_FOUND, BoardErrorCode.FORBIDDEN, BoardErrorCode.UNAVAILABLE
)


@router.get("/{board_id}/layout", response_model=BoardLayoutResponse, responses=LAYOUT_ERRORS)
@inject
async def get_layout(
    board_id: UUID,
    *,
    user: SessionUser,
    operation: GetLayout,
) -> BoardLayoutResponse:
    output = await operation.execute(GetLayoutInput(user.id, board_id))
    return BoardLayoutResponse.model_validate(output.value)


@layout_router.put(
    "/{board_id}/layout",
    response_model=BoardLayoutResponse,
    responses=error_responses(
        BoardErrorCode.NOT_FOUND,
        BoardErrorCode.FORBIDDEN,
        BoardErrorCode.UNAVAILABLE,
        BoardErrorCode.INVALID_LAYOUT_SOURCE,
        BoardErrorCode.LAYOUT_TOO_LARGE,
        BoardErrorCode.LAYOUT_CONFLICT,
        BoardErrorCode.LAYOUT_REVISION_EXHAUSTED,
    ),
)
@inject
async def save_layout(
    board_id: UUID,
    form: BoardLayoutSaveForm,
    *,
    user: SessionUser,
    operation: SaveLayout,
) -> BoardLayoutResponse:
    output = await operation.execute(
        SaveLayoutInput(
            user.id,
            board_id,
            expected_revision=form.expected_revision,
            document=form.document,
            reason=form.reason,
        )
    )
    return BoardLayoutResponse.model_validate(output.value)


router.include_router(layout_router)
