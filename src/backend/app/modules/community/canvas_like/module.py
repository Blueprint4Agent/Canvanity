"""Published Canvas reactions under current Board/Shelf policy."""

from uuid import UUID

from app.common.community_errors import CanvasErrorCode
from app.modules.community.common.domain.canvas_access import CanvasAccessPolicy
from app.modules.community.common.exceptions import CanvasException
from app.modules.community.common.interface import CanvasLikeResult
from app.modules.community.common.repository.canvas import CanvasRepository

from .interface import CanvasLikeModule


class CanvasLikeModuleImpl(CanvasLikeModule):
    def __init__(
        self,
        access: CanvasAccessPolicy,
        repository: CanvasRepository,
    ):
        self.access = access
        self.repository = repository

    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasLikeResult:
        async with self.repository.transaction(write=False) as tx:
            await self.access.read_context(
                tx, user_id, canvas_id, view="publication", metadata_only=True
            )
            return await tx.like_state(canvas_id, user_id)

    async def set(self, user_id: int, canvas_id: UUID, *, liked: bool) -> CanvasLikeResult:
        async with self.repository.transaction() as tx:
            context = await self.access.read_context(
                tx, user_id, canvas_id, view="publication", write=True, metadata_only=True
            )
            if not context.actions["react"]:
                raise CanvasException(CanvasErrorCode.FORBIDDEN)
            await tx.set_like(canvas_id, user_id, liked=liked)
            return await tx.like_state(canvas_id, user_id)
