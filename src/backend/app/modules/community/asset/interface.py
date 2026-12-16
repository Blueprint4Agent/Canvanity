from collections.abc import AsyncIterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True, kw_only=True)
class AssetResult:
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


class AssetModule(Protocol):
    async def upload(
        self, user_id: int, canvas_id: UUID, chunks: AsyncIterable[bytes]
    ) -> AssetResult: ...
    async def read(
        self, user_id: int | None, canvas_id: UUID, asset_id: UUID, *, view: str | None = None
    ) -> bytes: ...
    async def delete(self, user_id: int, canvas_id: UUID, asset_id: UUID) -> None: ...
