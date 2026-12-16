from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from app.modules.community.common.domain.asset import CleanupClaim
from app.modules.community.common.domain.asset_keys import AssetNamespace
from app.modules.community.common.domain.canvas_access import CanvasAccessReader
from app.modules.community.common.domain.entity import Asset, Canvas


class AssetTransaction(Protocol):
    @property
    def context(self) -> CanvasAccessReader: ...
    async def asset(self, asset_id: UUID, *, locked: bool = False) -> Asset | None: ...
    async def publication_ref(self, canvas_id: UUID, asset_id: UUID) -> bool: ...
    async def reserve(
        self,
        canvas: Canvas,
        user_id: int,
        *,
        asset_id: UUID,
        object_key: str,
        fingerprint: str,
        location: dict,
        byte_size: int,
        width: int,
        height: int,
        frame_count: int,
        sha256: str,
    ) -> Asset: ...
    async def ready(self, asset: Asset) -> None: ...
    async def request_delete(self, asset: Asset) -> None: ...


class AssetRepository(Protocol):
    def transaction(
        self, *, write: bool = True
    ) -> AbstractAsyncContextManager[AssetTransaction]: ...
    async def upload_failed(
        self, asset_id: UUID, *, namespace: AssetNamespace = "canvas-assets"
    ) -> None: ...
    async def due(self, *, limit: int) -> list[UUID]: ...
    async def claim(
        self, job_id: UUID, fingerprint: str, location: dict | None = None
    ) -> CleanupClaim | None: ...
    async def finish(self, claim: CleanupClaim, *, error: str | None = None) -> bool: ...
    async def retry(self, job_id: UUID) -> bool: ...
    async def inventory(self, *, limit: int = 50) -> list[dict]: ...
