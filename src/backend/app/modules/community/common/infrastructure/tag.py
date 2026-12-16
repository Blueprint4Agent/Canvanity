from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Uuid, delete, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.common.community.errors import (
    AuthErrorCode,
    AuthException,
    CanvasErrorCode,
    CanvasException,
    TagErrorCode,
    TagException,
)
from app.common.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagResponse,
    TagSearchQuery,
    normalize_tag_name,
)
from app.infrastructure.database.base import Base
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.infrastructure.users import users
from app.modules.community.common.repository import TagRepository as TagRepositoryPort


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        CheckConstraint("length(name) BETWEEN 1 AND 40", name="ck_tag_name_length"),
        CheckConstraint(
            "length(normalized_name) BETWEEN 1 AND 80", name="ck_tag_normalized_name_length"
        ),
        Index("uq_tag_normalized_name", "normalized_name", unique=True),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(40))
    normalized_name: Mapped[str] = mapped_column(
        String(80).with_variant(String(80, collation="C"), "postgresql")
    )


class CanvasTag(Base):
    __tablename__ = "canvas_tags"
    __table_args__ = (Index("ix_canvas_tags_tag", "tag_id"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        ForeignKey("tags.id", ondelete="RESTRICT"), primary_key=True
    )


class TagTransaction:
    def __init__(self, db: AsyncSession):
        self._db = db

    async def canvas_tags(self, canvas_id: UUID) -> list[TagResponse]:
        rows = (
            await self._db.scalars(
                select(Tag)
                .join(CanvasTag, CanvasTag.tag_id == Tag.id)
                .where(CanvasTag.canvas_id == canvas_id)
                .order_by(Tag.normalized_name, Tag.id)
            )
        ).all()
        return [TagResponse.model_validate(row) for row in rows]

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


class TagRepository(TagRepositoryPort):
    def __init__(self, db: OpenSession):
        self._open = db

    async def search(self, query: TagSearchQuery) -> TagCatalogResponse:
        _, key = normalize_tag_name(query.q, allow_empty=True)
        try:
            async with self._open() as db:
                rows = (
                    await db.scalars(
                        select(Tag)
                        .where(Tag.normalized_name.contains(key, autoescape=True))
                        .order_by(Tag.normalized_name, Tag.id)
                        .limit(query.limit)
                    )
                ).all()
                return TagCatalogResponse(items=[TagResponse.model_validate(row) for row in rows])
        except SQLAlchemyError as error:
            raise TagException(TagErrorCode.UNAVAILABLE) from error

    async def get_or_create(self, user_id: int, form: TagCreateForm) -> TagCreationResult:
        name, key = normalize_tag_name(form.name)
        try:
            async with self._open() as db:
                if db.bind.dialect.name == "sqlite":
                    await db.execute(text("BEGIN IMMEDIATE"))
                active = await db.scalar(
                    select(users.c.id)
                    .where(users.c.id == user_id, users.c.is_active.is_(True))
                    .with_for_update(read=True)
                )
                if active is None:
                    raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
                insert = sqlite_insert if db.bind.dialect.name == "sqlite" else pg_insert
                new_id = await db.scalar(
                    insert(Tag)
                    .values(id=uuid4(), name=name, normalized_name=key)
                    .on_conflict_do_nothing(index_elements=[Tag.normalized_name])
                    .returning(Tag.id)
                )
                tag = await db.scalar(select(Tag).where(Tag.normalized_name == key))
                if tag is None:
                    raise TagException(TagErrorCode.UNAVAILABLE)
                result = TagCreationResult(
                    TagResponse.model_validate(tag), created=new_id is not None
                )
                await db.commit()
                return result
        except SQLAlchemyError as error:
            raise TagException(TagErrorCode.UNAVAILABLE) from error
