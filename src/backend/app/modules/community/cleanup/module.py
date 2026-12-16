"""Fence deletion leases in the database. Delete immutable keys outside transactions."""

from datetime import UTC, date, datetime
from typing import Protocol
from uuid import UUID

from app.common.community.asset_keys import valid_asset_key
from app.common.community.canvas_limits import CANVAS_VIEW_CLEANUP_BATCH_SIZE
from app.common.community.window import view_window_start
from app.modules.community.common.repository import AssetRepository, CanvasStatsRepository

from .domain.storage import CleanupTarget
from .interface import AssetCleanupModule, ViewRetentionModule


class AssetCleanupModuleImpl(AssetCleanupModule):
    def __init__(self, repository: AssetRepository, storage: CleanupTarget):
        self._repository: AssetRepository[object] = repository
        self._storage = storage

    async def retry(self, job_id: UUID) -> bool:
        return await self._repository.retry(job_id)

    async def inventory(self, *, limit: int) -> list[dict]:
        return await self._repository.inventory(limit=limit)

    async def drain(self, *, limit: int = 20) -> dict[str, int]:
        if not 1 <= limit <= 100:
            raise ValueError("Cleanup limit must be between 1 and 100.")
        counts = {"done": 0, "failed": 0, "skipped": 0}
        for job_id in await self._repository.due(limit=limit):
            claim = await self._repository.claim(
                job_id, self._storage.fingerprint, self._storage.descriptor
            )
            if claim is None:
                counts["skipped"] += 1
                continue
            error = (
                await self._storage.remove(claim.object_key)
                if valid_asset_key(claim.object_key, claim.asset_id)
                else "invalid_key"
            )
            acknowledged = await self._repository.finish(claim, error=error)
            counts["skipped" if not acknowledged else "failed" if error else "done"] += 1
        return counts


class ViewPruner(Protocol):
    async def prune_views(self, before: date, *, limit: int) -> int: ...


class ViewRetentionModuleImpl(ViewRetentionModule):
    def __init__(self, repository: CanvasStatsRepository):
        self._repository: CanvasStatsRepository[ViewPruner] = repository

    async def prune(self, *, at: datetime | None, limit: int) -> int:
        if type(limit) is not int or not 1 <= limit <= CANVAS_VIEW_CLEANUP_BATCH_SIZE:
            raise ValueError("Invalid view cleanup batch size.")
        async with self._repository.transaction() as tx:
            return await tx.prune_views(view_window_start(at or datetime.now(UTC)), limit=limit)
