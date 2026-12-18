"""Guarded versioned Board image responses."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from pydantic import BeforeValidator, Field

from app.common.community_errors import AssetErrorCode, BoardErrorCode
from app.common.domain.community.board_policy import BoardMediaSlot
from app.common.domain.community.values import MAX_INT32
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.dependencies.uploads import BoardMediaRoute, parse_multipart_integer, upload_chunks
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import AuditReason, RequestModel
from app.routers.common.responses import BoardMediaSummary, ResponseModel
from app.usecases.board_media.read_board_media import Input as ReadBoardMediaInput, ReadBoardMedia
from app.usecases.board_media.remove_board_media import (
    Input as RemoveBoardMediaInput,
    RemoveBoardMedia,
)
from app.usecases.board_media.upload_board_media import (
    Input as UploadBoardMediaInput,
    UploadBoardMedia,
)

BoardMediaRevision = Annotated[int, Field(ge=0, le=MAX_INT32, strict=True)]
MultipartRevision = Annotated[BoardMediaRevision, BeforeValidator(parse_multipart_integer)]


class BoardMediaChangeForm(RequestModel):
    expected_revision: BoardMediaRevision
    reason: AuditReason


class BoardMediaMultipartError(ResponseModel):
    detail: str


class BoardMediaUpdateResponse(ResponseModel):
    board_id: UUID
    slot: BoardMediaSlot
    media: BoardMediaSummary | None
    board_revision: int
    changed: bool


router = APIRouter(route_class=BoardMediaRoute)
WRITE_CODES = (
    BoardErrorCode.NOT_FOUND,
    BoardErrorCode.FORBIDDEN,
    BoardErrorCode.CONFLICT,
    BoardErrorCode.REVISION_EXHAUSTED,
    BoardErrorCode.UNAVAILABLE,
)


@router.put(
    "/boards/{board_id}/media/{slot}",
    response_model=BoardMediaUpdateResponse,
    responses={
        **error_responses(
            *WRITE_CODES,
            BoardErrorCode.MEDIA_LIMIT_REACHED,
            BoardErrorCode.MEDIA_CONFLICT,
            AssetErrorCode.INVALID_IMAGE,
            AssetErrorCode.TOO_LARGE,
            AssetErrorCode.UNAVAILABLE,
        ),
        status.HTTP_400_BAD_REQUEST: {
            "model": BoardMediaMultipartError,
            "description": "multipart 파일/필드 개수 또는 텍스트 part 한도 초과.",
        },
    },
    dependencies=[Depends(private_no_store)],
)
@inject
async def upload_board_media(
    board_id: UUID,
    slot: BoardMediaSlot,
    response: Response,
    expected_revision: Annotated[MultipartRevision, Form()],
    reason: Annotated[AuditReason, Form()],
    file: UploadFile = File(...),
    *,
    user: SessionUser,
    operation: UploadBoardMedia,
) -> BoardMediaUpdateResponse:
    async with upload_chunks(file) as chunks:
        result = (
            await operation.execute(
                UploadBoardMediaInput(
                    user.id,
                    board_id,
                    slot,
                    expected_revision=expected_revision,
                    reason=reason,
                    chunks=chunks,
                )
            )
        ).value
    response.headers["Location"] = result.media.url
    return BoardMediaUpdateResponse.model_validate(result)


@router.delete(
    "/boards/{board_id}/media/{slot}",
    response_model=BoardMediaUpdateResponse,
    responses=error_responses(*WRITE_CODES),
    dependencies=[Depends(private_no_store)],
)
@inject
async def remove_board_media(
    board_id: UUID,
    slot: BoardMediaSlot,
    form: BoardMediaChangeForm,
    *,
    user: SessionUser,
    operation: RemoveBoardMedia,
) -> BoardMediaUpdateResponse:
    output = await operation.execute(
        RemoveBoardMediaInput(
            user.id,
            board_id,
            slot,
            expected_revision=form.expected_revision,
            reason=form.reason,
        )
    )
    return BoardMediaUpdateResponse.model_validate(output.value)


@router.get(
    "/boards/{board_id}/media/{slot}/{asset_id}",
    response_class=Response,
    openapi_extra={"security": [{}]},
    responses={
        status.HTTP_200_OK: {
            "description": "현재 Board 이미지.",
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}},
        },
        **error_responses(
            BoardErrorCode.NOT_FOUND,
            BoardErrorCode.MEDIA_NOT_FOUND,
            BoardErrorCode.UNAVAILABLE,
            AssetErrorCode.UNAVAILABLE,
        ),
    },
)
@inject
async def read_board_media(
    board_id: UUID,
    slot: BoardMediaSlot,
    asset_id: UUID,
    *,
    user: OptionalTokenUser,
    operation: ReadBoardMedia,
) -> Response:
    data = (
        await operation.execute(
            ReadBoardMediaInput(user.id if user else None, board_id, slot, asset_id)
        )
    ).value
    return Response(
        data,
        media_type="image/webp",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="{asset_id}.webp"',
        },
    )
