"""Private Canvas images with durable upload intent and cleanup, outside DB locks."""

import asyncio
import hashlib
from collections.abc import AsyncIterable
from uuid import UUID, uuid4

from app.common.community_errors import AssetErrorCode, CanvasErrorCode
from app.common.domain.community.canvas_fields import as_utc
from app.common.logging import report_error
from app.modules.community.asset.interface import AssetResult
from app.modules.community.common.domain.canvas_access import CanvasAccessPolicy
from app.modules.community.common.domain.entity import Asset
from app.modules.community.common.domain.image import ImageEncoder, ImageStorage
from app.modules.community.common.exceptions import AssetException, CanvasException
from app.modules.community.common.repository.asset import AssetRepository

from .interface import AssetModule


class AssetModuleImpl(AssetModule):
    def __init__(
        self,
        access: CanvasAccessPolicy,
        repository: AssetRepository,
        storage: ImageStorage,
        encoder: ImageEncoder,
    ):
        self.access = access
        self.repository = repository
        self.storage = storage
        self.encoder = encoder

    @staticmethod
    def summary(asset: Asset) -> AssetResult:
        return AssetResult(
            id=asset.id,
            canvas_id=asset.canvas_id,
            content_type=asset.content_type,
            byte_size=asset.byte_size,
            width=asset.width,
            height=asset.height,
            frame_count=asset.frame_count,
            state=asset.state,
            expires_at=as_utc(asset.expires_at) if asset.expires_at else None,
            created_at=as_utc(asset.created_at),
            url=f"/api/v1/canvases/{asset.canvas_id}/assets/{asset.id}",
        )

    async def _failed(self, asset_id: UUID) -> None:
        try:
            await self.repository.upload_failed(asset_id)
        except AssetException as error:
            # The put-before-cleanup reservation remains durable even if this acceleration fails.
            report_error(error, code="ASSET_CLEANUP_DEFERRED")

    async def upload(
        self, user_id: int, canvas_id: UUID, chunks: AsyncIterable[bytes]
    ) -> AssetResult:
        async with self.repository.transaction(write=False) as tx:
            board, member, canvas = await self.access.context(tx.context, user_id, canvas_id)
            await self.access.require_write(tx.context, board, member, canvas.shelf_id)
            if canvas.status != "draft":
                raise CanvasException(CanvasErrorCode.INVALID_STATE)
        image = await self.encoder.encode(chunks)
        asset_id = uuid4()
        key = f"canvas-assets/{asset_id}/{uuid4().hex}.webp"
        async with self.repository.transaction() as tx:
            board, member, canvas = await self.access.context(
                tx.context, user_id, canvas_id, write=True
            )
            await self.access.require_write(tx.context, board, member, canvas.shelf_id)
            if canvas.status != "draft":
                raise CanvasException(CanvasErrorCode.INVALID_STATE)
            await tx.reserve(
                canvas,
                user_id,
                asset_id=asset_id,
                object_key=key,
                fingerprint=self.storage.fingerprint,
                location=self.storage.descriptor,
                byte_size=len(image.data),
                width=image.width,
                height=image.height,
                frame_count=image.frames,
                sha256=hashlib.sha256(image.data).hexdigest(),
            )
        try:
            await self.storage.put(key, image.data)
            async with self.repository.transaction() as tx:
                board, member, canvas = await self.access.context(
                    tx.context, user_id, canvas_id, write=True
                )
                await self.access.require_write(tx.context, board, member, canvas.shelf_id)
                if canvas.status != "draft":
                    raise CanvasException(CanvasErrorCode.INVALID_STATE)
                asset = await tx.asset(asset_id, locked=True)
                if asset is None:
                    raise AssetException(AssetErrorCode.CONFLICT)
                await tx.ready(asset)
                result = self.summary(asset)
        except BaseException:
            await asyncio.shield(self._failed(asset_id))
            raise
        return result

    async def read(
        self,
        user_id: int | None,
        canvas_id: UUID,
        asset_id: UUID,
        *,
        view: str | None = None,
    ) -> bytes:
        async with self.repository.transaction(write=False) as tx:
            context = await self.access.read_context(tx.context, user_id, canvas_id, view=view)
            canvas, publication = context.canvas, context.publication
            asset = await tx.asset(asset_id)
            if asset is None or asset.canvas_id != canvas.id or asset.state != "ready":
                raise AssetException(AssetErrorCode.NOT_FOUND)
            if publication is not None and not await tx.publication_ref(canvas.id, asset.id):
                raise AssetException(AssetErrorCode.NOT_FOUND)
            key, fingerprint, size, digest = (
                asset.object_key,
                asset.storage_fingerprint,
                asset.byte_size,
                asset.sha256,
            )
        if fingerprint != self.storage.fingerprint:
            raise AssetException(AssetErrorCode.UNAVAILABLE)
        image = await self.storage.read(key, size=size, digest=digest)
        if image is None:
            raise AssetException(AssetErrorCode.NOT_FOUND)
        return image

    async def delete(self, user_id: int, canvas_id: UUID, asset_id: UUID) -> None:
        async with self.repository.transaction() as tx:
            _, _, canvas = await self.access.context(tx.context, user_id, canvas_id, write=True)
            asset = await tx.asset(asset_id, locked=True)
            if asset is None or asset.canvas_id != canvas.id:
                raise AssetException(AssetErrorCode.NOT_FOUND)
            await tx.request_delete(asset)
