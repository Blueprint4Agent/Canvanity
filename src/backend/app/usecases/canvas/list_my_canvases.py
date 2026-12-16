from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.canvas_list.interface import (
    CanvasListModule,
    CanvasListQuery,
    CanvasListResult,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    status: Literal["draft", "trashed", "all"] = "draft"
    publication: Literal["all", "published", "unpublished"] = "all"
    board_id: UUID | None = None
    shelf_id: UUID | None = None
    sort: Literal["last_modified"] = "last_modified"
    limit: int = 20
    cursor: str | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: CanvasListResult


class ListMyCanvases(BaseUseCase[Input, Output]):
    def __init__(self, module: CanvasListModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        query = CanvasListQuery(
            status=data.status,
            publication=data.publication,
            board_id=data.board_id,
            shelf_id=data.shelf_id,
            sort=data.sort,
            limit=data.limit,
            cursor=data.cursor,
        )
        return Output(await self._module.list(data.user_id, query))
