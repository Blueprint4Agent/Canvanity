from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Response, UploadFile, status

from app.common.community_errors import AssetErrorCode, CanvasErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.dependencies.uploads import upload_chunks
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import ResponseModel
from app.usecases.asset.delete_asset import DeleteAsset, Input as DeleteAssetInput
from app.usecases.asset.read_asset import Input as ReadAssetInput, ReadAsset
from app.usecases.asset.upload_asset import Input as UploadAssetInput, UploadAsset


class AssetResponse(ResponseModel):
    id: UUID
    canvas_id: UUID
    content_type: Literal["image/webp"]
    byte_size: int
    width: int
    height: int
    frame_count: int
    state: Literal["ready"]
    expires_at: datetime | None
    created_at: datetime
    url: str


router = APIRouter()
COMMON = (
    CanvasErrorCode.NOT_FOUND,
    CanvasErrorCode.FORBIDDEN,
    CanvasErrorCode.INVALID_STATE,
    CanvasErrorCode.UNAVAILABLE,
)


@router.post(
    "/canvases/{canvas_id}/assets",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        *COMMON,
        AssetErrorCode.INVALID_IMAGE,
        AssetErrorCode.TOO_LARGE,
        AssetErrorCode.CONFLICT,
        AssetErrorCode.UNAVAILABLE,
        AssetErrorCode.LIMIT_REACHED,
    ),
    dependencies=[Depends(private_no_store)],
)
@inject
async def upload_asset(
    canvas_id: UUID,
    response: Response,
    file: UploadFile = File(...),
    *,
    user: SessionUser,
    operation: UploadAsset,
) -> AssetResponse:
    async with upload_chunks(file) as chunks:
        asset = (await operation.execute(UploadAssetInput(user.id, canvas_id, chunks))).value
    response.headers["Location"] = asset.url
    return AssetResponse.model_validate(asset)


@router.get(
    "/canvases/{canvas_id}/assets/{asset_id}",
    openapi_extra={"security": [{}]},
    responses={
        status.HTTP_200_OK: {
            "description": "Private normalized image.",
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}},
        },
        **error_responses(*COMMON, AssetErrorCode.NOT_FOUND, AssetErrorCode.UNAVAILABLE),
    },
    response_class=Response,
)
@inject
async def read_asset(
    canvas_id: UUID,
    asset_id: UUID,
    view: Literal["draft", "publication"] | None = None,
    *,
    user: OptionalTokenUser,
    operation: ReadAsset,
) -> Response:
    data = (
        await operation.execute(
            ReadAssetInput(user.id if user else None, canvas_id, asset_id, view=view)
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


@router.delete(
    "/canvases/{canvas_id}/assets/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(
        *COMMON, AssetErrorCode.NOT_FOUND, AssetErrorCode.REFERENCED, AssetErrorCode.UNAVAILABLE
    ),
    dependencies=[Depends(private_no_store)],
)
@inject
async def delete_asset(
    canvas_id: UUID,
    asset_id: UUID,
    *,
    user: SessionUser,
    operation: DeleteAsset,
) -> None:
    await operation.execute(DeleteAssetInput(user.id, canvas_id, asset_id))
