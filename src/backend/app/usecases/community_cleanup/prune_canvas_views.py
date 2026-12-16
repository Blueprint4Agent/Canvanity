from dataclasses import dataclass
from datetime import datetime

from app.common.domain.community.canvas_limits import CANVAS_VIEW_CLEANUP_BATCH_SIZE
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.community.view_retention.interface import ViewRetentionModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    at: datetime | None
    limit: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: int


class PruneCanvasViews(BaseUseCase[Input, Output]):
    def __init__(self, views: ViewRetentionModule):
        self._views = views

    async def execute(self, data: Input) -> Output:
        return Output(await self._views.prune(at=data.at, limit=data.limit))


@inject
async def cleanup_canvas_views(
    *,
    at: datetime | None = None,
    limit: int = CANVAS_VIEW_CLEANUP_BATCH_SIZE,
    operation: PruneCanvasViews,
) -> int:
    return (await operation.execute(Input(at, limit))).value
