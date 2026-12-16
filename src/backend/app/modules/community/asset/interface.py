from collections.abc import AsyncIterable
from typing import Protocol
from uuid import UUID

from app.common.domain.community.asset import AssetResponse


class AssetModule(Protocol):
    async def upload(
        self, user_id: int, canvas_id: UUID, chunks: AsyncIterable[bytes]
    ) -> AssetResponse: ...
    async def read(
        self, user_id: int | None, canvas_id: UUID, asset_id: UUID, *, view: str | None = None
    ) -> bytes: ...
    async def delete(self, user_id: int, canvas_id: UUID, asset_id: UUID) -> None: ...
