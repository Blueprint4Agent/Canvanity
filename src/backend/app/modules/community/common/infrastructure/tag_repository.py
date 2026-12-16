from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.community_errors import CanvasErrorCode
from app.modules.community.common.exceptions import CanvasException
from app.modules.community.common.interface import TagResult

from .schema import CanvasTag, Tag


class TagTransaction:
    def __init__(self, db: AsyncSession):
        self._db = db

    async def canvas_tags(self, canvas_id: UUID) -> list[TagResult]:
        rows = (
            await self._db.scalars(
                select(Tag)
                .join(CanvasTag, CanvasTag.tag_id == Tag.id)
                .where(CanvasTag.canvas_id == canvas_id)
                .order_by(Tag.normalized_name, Tag.id)
            )
        ).all()
        return [TagResult(id=row.id, name=row.name) for row in rows]

    async def replace_canvas_tags(self, canvas_id: UUID, tag_ids: list[UUID]) -> bool:
        requested = set(tag_ids)
        if requested:
            found = set(
                (
                    await self._db.scalars(
                        select(Tag.id)
                        .where(Tag.id.in_(requested))
                        .order_by(Tag.id)
                        .with_for_update(read=True)
                    )
                ).all()
            )
            if found != requested:
                raise CanvasException(CanvasErrorCode.INVALID_TAGS)
        existing = set(
            (
                await self._db.scalars(
                    select(CanvasTag.tag_id).where(CanvasTag.canvas_id == canvas_id)
                )
            ).all()
        )
        if existing == requested:
            return False
        await self._db.execute(delete(CanvasTag).where(CanvasTag.canvas_id == canvas_id))
        self._db.add_all(CanvasTag(canvas_id=canvas_id, tag_id=tag_id) for tag_id in requested)
        await self._db.flush()
        return True
