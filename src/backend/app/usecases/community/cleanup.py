from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.common.community.canvas_limits import CANVAS_VIEW_CLEANUP_BATCH_SIZE
from app.common.usecase import BaseInput, BaseUseCase
from app.injection import inject
from app.modules.community.cleanup.interface import AssetCleanupModule, ViewRetentionModule

from .result import Result


@dataclass(frozen=True, slots=True)
class CleanupAssetsInput(BaseInput):
    limit: int
    retry_id: UUID | None


class CleanupAssets(BaseUseCase[CleanupAssetsInput, Result[dict]]):
    def __init__(self, assets: AssetCleanupModule):
        self._assets = assets

    async def execute(self, data: CleanupAssetsInput) -> Result[dict]:
        if data.retry_id is not None:
            await self._assets.retry(data.retry_id)
        counts = await self._assets.drain(limit=data.limit)
        attention = await self._assets.inventory(limit=data.limit)
        return Result({**counts, "attention": attention})


@inject
async def cleanup_assets(*, limit: int, retry_id: UUID | None, operation: CleanupAssets) -> dict:
    return (await operation.execute(CleanupAssetsInput(limit, retry_id))).value


@dataclass(frozen=True, slots=True)
class PruneCanvasViewsInput(BaseInput):
    at: datetime | None
    limit: int


class PruneCanvasViews(BaseUseCase[PruneCanvasViewsInput, Result[int]]):
    def __init__(self, views: ViewRetentionModule):
        self._views = views

    async def execute(self, data: PruneCanvasViewsInput) -> Result[int]:
        return Result(await self._views.prune(at=data.at, limit=data.limit))


@inject
async def cleanup_canvas_views(
    *,
    at: datetime | None = None,
    limit: int = CANVAS_VIEW_CLEANUP_BATCH_SIZE,
    operation: PruneCanvasViews,
) -> int:
    return (await operation.execute(PruneCanvasViewsInput(at, limit))).value
