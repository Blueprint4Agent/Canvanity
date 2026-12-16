"""Published Canvas reactions under current Board/Shelf policy."""

from uuid import UUID

from app.common.community.canvas import CanvasLikeResponse
from app.common.community.errors import CanvasErrorCode, CanvasException
from app.modules.community.canvas.interface import CanvasLikeModule
from app.modules.community.common.infrastructure.canvas import CanvasTransaction
from app.modules.community.common.infrastructure.canvas_access import CanvasAccess
from app.modules.community.common.repository import CanvasRepository


class CanvasLikeModuleImpl(CanvasLikeModule):
    def __init__(
        self,
        access: CanvasAccess,
        repository: CanvasRepository,
    ):
        self.access = access
        self.repository: CanvasRepository[CanvasTransaction] = repository

    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasLikeResponse:
        async with self.repository.transaction(write=False) as tx:
            await self.access.read_context(
                tx, user_id, canvas_id, view="publication", metadata_only=True
            )
            return await tx.like_state(canvas_id, user_id)

    async def set(self, user_id: int, canvas_id: UUID, *, liked: bool) -> CanvasLikeResponse:
        async with self.repository.transaction() as tx:
            context = await self.access.read_context(
                tx, user_id, canvas_id, view="publication", write=True, metadata_only=True
            )
            if not context.actions["react"]:
                raise CanvasException(CanvasErrorCode.FORBIDDEN)
            await tx.set_like(canvas_id, user_id, liked=liked)
            return await tx.like_state(canvas_id, user_id)
