from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID, uuid4

from pydantic import (
    ValidationError,
)
from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, defer, mapped_column

from app.common.community.canvas import (
    CANVAS_FIELDS,
    MAX_CANVAS_REVISION,
    CanvasContent,
    CanvasCreateForm,
    CanvasDocumentSaveForm,
    CanvasImageNode,
    CanvasLikeResponse,
    CanvasPatchForm,
    CanvasPublishForm,
    utc_now,
)
from app.common.community.errors import CanvasErrorCode, CanvasException
from app.common.community.tag import TagResponse
from app.infrastructure.database.base import Base
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.infrastructure.board import BoardTransaction, Shelf
from app.modules.community.common.infrastructure.tag import TagTransaction
from app.modules.community.common.repository import CanvasRepository as CanvasRepositoryPort


class Canvas(Base):
    __tablename__ = "canvases"
    __table_args__ = (
        Index("uq_canvas_board_id", "board_id", "id", unique=True),
        ForeignKeyConstraint(
            ["board_id", "shelf_id"],
            ["shelves.board_id", "shelves.id"],
            ondelete="RESTRICT",
            name="fk_canvas_shelf",
        ),
        CheckConstraint("status IN ('draft','trashed')", name="ck_canvas_status"),
        CheckConstraint("visibility IN ('public','members')", name="ck_canvas_visibility"),
        CheckConstraint("revision >= 0", name="ck_canvas_revision"),
        CheckConstraint(
            "(status = 'draft' AND trashed_at IS NULL) OR (status = 'trashed' AND trashed_at IS NOT NULL)",
            name="ck_canvas_trash_state",
        ),
        Index("ix_canvases_board_shelf", "board_id", "shelf_id"),
        Index("ix_canvases_author_id", "author_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="RESTRICT"))
    shelf_id: Mapped[UUID] = mapped_column(Uuid)
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    status: Mapped[str] = mapped_column(String(12), default="draft", server_default="draft")
    visibility: Mapped[str] = mapped_column(String(10), default="members", server_default="members")
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    trashed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasDocument(Base):
    __tablename__ = "canvas_documents"
    __table_args__ = (CheckConstraint("revision >= 0", name="ck_canvas_document_revision"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    document: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasLike(Base):
    __tablename__ = "canvas_likes"
    __table_args__ = (Index("ix_canvas_likes_user", "user_id"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasPublicationCounter(Base):
    """Persistent state CAS token, including transitions to an unpublished state."""

    __tablename__ = "canvas_publication_counters"
    __table_args__ = (CheckConstraint("revision >= 0", name="ck_publication_counter_revision"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")


class CanvasPublication(Base):
    __tablename__ = "canvas_publications"
    __table_args__ = (
        CheckConstraint("publication_revision > 0", name="ck_publication_revision"),
        CheckConstraint(
            "source_metadata_revision >= 0 AND source_document_revision >= 0",
            name="ck_publication_source_revisions",
        ),
        CheckConstraint("visibility IN ('public','members')", name="ck_publication_visibility"),
        Index("ix_canvas_publications_published", "published_at", "canvas_id"),
    )
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    publication_revision: Mapped[int] = mapped_column(BigInteger)
    source_metadata_revision: Mapped[int] = mapped_column(BigInteger)
    source_document_revision: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500))
    visibility: Mapped[str] = mapped_column(String(10))
    document: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CanvasPublicationTag(Base):
    __tablename__ = "canvas_publication_tags"
    __table_args__ = (
        CheckConstraint("position >= 0 AND position < 10", name="ck_publication_tag_position"),
        UniqueConstraint("canvas_id", "position", name="uq_publication_tag_position"),
        Index("ix_publication_tags_tag", "tag_id", "canvas_id"),
    )
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvas_publications.canvas_id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        ForeignKey("tags.id", ondelete="RESTRICT"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(40))
    position: Mapped[int] = mapped_column(Integer)


class CanvasTransaction:
    def __init__(self, db: AsyncSession):
        self._db = db
        self.board = BoardTransaction(db)

    async def board_id(self, canvas_id: UUID) -> UUID | None:
        return await self._db.scalar(select(Canvas.board_id).where(Canvas.id == canvas_id))

    async def canvas(
        self, canvas_id: UUID, *, locked: bool = False, shared: bool = False
    ) -> Canvas | None:
        statement = select(Canvas).where(Canvas.id == canvas_id)
        return await self._db.scalar(
            statement.with_for_update(read=shared) if locked or shared else statement
        )

    async def document(self, canvas_id: UUID) -> CanvasDocument | None:
        return await self._db.get(CanvasDocument, canvas_id)

    async def tags(self, canvas_id: UUID) -> list[TagResponse]:
        return await TagTransaction(self._db).canvas_tags(canvas_id)

    async def publication(
        self, canvas_id: UUID, *, metadata_only: bool = False
    ) -> CanvasPublication | None:
        if metadata_only:
            return await self._db.scalar(
                select(CanvasPublication)
                .where(CanvasPublication.canvas_id == canvas_id)
                .options(defer(CanvasPublication.document, raiseload=True))
            )
        return await self._db.get(CanvasPublication, canvas_id)

    async def like_state(self, canvas_id: UUID, user_id: int | None) -> CanvasLikeResponse:
        count = await self._db.scalar(
            select(func.count()).select_from(CanvasLike).where(CanvasLike.canvas_id == canvas_id)
        )
        liked = (
            user_id is not None and await self._db.get(CanvasLike, (canvas_id, user_id)) is not None
        )
        return CanvasLikeResponse(count=count, liked=liked)

    async def set_like(self, canvas_id: UUID, user_id: int, *, liked: bool) -> None:
        # The service holds the Board write lock before reaching this mutation.
        row = await self._db.get(CanvasLike, (canvas_id, user_id))
        if liked and row is None:
            self._db.add(CanvasLike(canvas_id=canvas_id, user_id=user_id))
        elif not liked and row is not None:
            await self._db.delete(row)
        await self._db.flush()

    async def publication_revision(self, canvas_id: UUID) -> int:
        counter = await self._db.get(CanvasPublicationCounter, canvas_id)
        return counter.revision if counter is not None else 0

    async def publication_tags(self, canvas_id: UUID) -> list[TagResponse]:
        rows = (
            await self._db.scalars(
                select(CanvasPublicationTag)
                .where(CanvasPublicationTag.canvas_id == canvas_id)
                .order_by(CanvasPublicationTag.position)
            )
        ).all()
        return [TagResponse(id=row.tag_id, name=row.name) for row in rows]

    async def _advance_publication(self, canvas_id: UUID) -> int:
        counter = await self._db.get(CanvasPublicationCounter, canvas_id)
        if counter is None:
            counter = CanvasPublicationCounter(canvas_id=canvas_id, revision=0)
            self._db.add(counter)
        if counter.revision >= MAX_CANVAS_REVISION:
            raise CanvasException(
                CanvasErrorCode.PUBLICATION_CONFLICT, {"current_revision": counter.revision}
            )
        counter.revision += 1
        await self._db.flush()
        return counter.revision

    async def check_publication_revision(self, canvas_id: UUID, expected: int) -> int:
        current = await self.publication_revision(canvas_id)
        if current != expected:
            raise CanvasException(
                CanvasErrorCode.PUBLICATION_CONFLICT, {"current_revision": current}
            )
        return current

    async def publish(self, canvas: Canvas, form: CanvasPublishForm) -> CanvasPublication:
        from app.modules.community.common.infrastructure.asset import AssetTransaction

        document = await self._db.scalar(
            select(CanvasDocument).where(CanvasDocument.canvas_id == canvas.id).with_for_update()
        )
        if document is None:
            raise CanvasException(CanvasErrorCode.UNAVAILABLE)
        if canvas.revision != form.expected_metadata_revision:
            raise CanvasException(CanvasErrorCode.CONFLICT, {"current_revision": canvas.revision})
        if document.revision != form.expected_document_revision:
            raise CanvasException(
                CanvasErrorCode.DOCUMENT_CONFLICT, {"current_revision": document.revision}
            )
        await self.check_publication_revision(canvas.id, form.expected_publication_revision)
        try:
            content = CanvasContent.model_validate(document.document)
        except ValidationError as error:
            raise CanvasException(CanvasErrorCode.DOCUMENT_INVALID) from error
        publication = await self.publication(canvas.id)
        if publication is not None and (
            publication.source_metadata_revision == canvas.revision
            and publication.source_document_revision == document.revision
        ):
            return publication
        revision = await self._advance_publication(canvas.id)
        values = {
            "publication_revision": revision,
            "source_metadata_revision": canvas.revision,
            "source_document_revision": document.revision,
            "title": canvas.title,
            "summary": canvas.summary,
            "visibility": canvas.visibility,
            "document": content.model_dump(mode="json"),
            "published_at": utc_now(),
        }
        if publication is None:
            publication = CanvasPublication(canvas_id=canvas.id, **values)
            self._db.add(publication)
        else:
            for key, value in values.items():
                setattr(publication, key, value)
        await self._db.flush()
        await self._db.execute(
            delete(CanvasPublicationTag).where(CanvasPublicationTag.canvas_id == canvas.id)
        )
        self._db.add_all(
            [
                CanvasPublicationTag(
                    canvas_id=canvas.id, tag_id=tag.id, name=tag.name, position=index
                )
                for index, tag in enumerate(await self.tags(canvas.id))
            ]
        )
        await AssetTransaction(self._db).replace_refs(
            canvas,
            {node.content.asset_id for node in content.nodes if isinstance(node, CanvasImageNode)},
            scope="publication",
        )
        await self._db.flush()
        return publication

    async def unpublish(self, canvas: Canvas) -> None:
        from app.modules.community.common.infrastructure.asset import AssetTransaction

        publication = await self.publication(canvas.id)
        if publication is None:
            return
        # Keep the common Document -> sorted Asset -> outbox order for both transitions.
        await self._db.scalar(
            select(CanvasDocument).where(CanvasDocument.canvas_id == canvas.id).with_for_update()
        )
        await self._advance_publication(canvas.id)
        await AssetTransaction(self._db).replace_refs(canvas, set(), scope="publication")
        await self._db.delete(publication)
        await self._db.flush()

    async def save_document(self, canvas: Canvas, form: CanvasDocumentSaveForm) -> int:
        # Same-session composition avoids a second transaction and circular initialization.
        from app.modules.community.common.infrastructure.asset import AssetTransaction

        document = await self._db.scalar(
            select(CanvasDocument).where(CanvasDocument.canvas_id == canvas.id).with_for_update()
        )
        if document is None:
            raise CanvasException(CanvasErrorCode.UNAVAILABLE)
        if document.revision != form.expected_revision or document.revision >= MAX_CANVAS_REVISION:
            raise CanvasException(
                CanvasErrorCode.DOCUMENT_CONFLICT, {"current_revision": document.revision}
            )
        revision = await self._db.scalar(
            update(CanvasDocument)
            .where(
                CanvasDocument.canvas_id == canvas.id,
                CanvasDocument.revision == form.expected_revision,
                CanvasDocument.revision < MAX_CANVAS_REVISION,
            )
            .values(
                document=form.document.model_dump(mode="json"),
                revision=CanvasDocument.revision + 1,
                updated_at=utc_now(),
            )
            .returning(CanvasDocument.revision)
        )
        if revision is None:
            current = await self._db.scalar(
                select(CanvasDocument.revision).where(CanvasDocument.canvas_id == canvas.id)
            )
            if current is None:
                raise CanvasException(CanvasErrorCode.UNAVAILABLE)
            raise CanvasException(CanvasErrorCode.DOCUMENT_CONFLICT, {"current_revision": current})
        asset_ids = {
            node.content.asset_id
            for node in form.document.nodes
            if isinstance(node, CanvasImageNode)
        }
        await AssetTransaction(self._db).replace_refs(canvas, asset_ids, scope="draft")
        return revision

    async def shelf(self, board_id: UUID, shelf_id: UUID) -> Shelf | None:
        return await self._db.scalar(
            select(Shelf).where(Shelf.board_id == board_id, Shelf.id == shelf_id)
        )

    async def create(self, board_id: UUID, user_id: int, form: CanvasCreateForm) -> Canvas:
        canvas = Canvas(
            board_id=board_id, author_id=user_id, **form.model_dump(exclude={"tag_ids"})
        )
        self._db.add(canvas)
        await self._db.flush()
        self._db.add(
            CanvasDocument(canvas_id=canvas.id, document=CanvasContent().model_dump(mode="json"))
        )
        await self._db.flush()
        await TagTransaction(self._db).replace_canvas_tags(canvas.id, form.tag_ids)
        return canvas

    async def patch(self, canvas: Canvas, form: CanvasPatchForm) -> None:
        changes = {
            key: getattr(form, key)
            for key in form.model_fields_set.intersection(CANVAS_FIELDS)
            if getattr(canvas, key) != getattr(form, key)
        }
        tags_changed = "tag_ids" in form.model_fields_set and await TagTransaction(
            self._db
        ).replace_canvas_tags(canvas.id, form.tag_ids)
        if not changes and not tags_changed:
            return
        for key, value in changes.items():
            setattr(canvas, key, value)
        self._touch(canvas)
        await self._db.flush()

    @staticmethod
    def _touch(canvas: Canvas) -> None:
        if canvas.revision >= MAX_CANVAS_REVISION:
            raise CanvasException(CanvasErrorCode.CONFLICT, {"current_revision": canvas.revision})
        canvas.revision += 1
        canvas.updated_at = utc_now()

    async def trash(self, canvas: Canvas) -> None:
        if canvas.status == "trashed":
            return
        await self.unpublish(canvas)
        canvas.status = "trashed"
        canvas.trashed_at = utc_now()
        self._touch(canvas)
        await self._db.flush()

    async def restore(self, canvas: Canvas) -> None:
        if canvas.status == "draft":
            return
        canvas.status, canvas.trashed_at = "draft", None
        self._touch(canvas)
        await self._db.flush()


CanvasTx = TypeVar("CanvasTx", bound=CanvasTransaction)


class CanvasUnitOfWork(Generic[CanvasTx]):
    transaction_type: type[CanvasTx]

    def __init__(self, db: OpenSession):
        self._open = db

    @asynccontextmanager
    async def transaction(self, *, write: bool = True) -> AsyncIterator[CanvasTx]:
        try:
            async with self._open() as db:
                if db.bind.dialect.name == "sqlite":
                    await db.execute(text("BEGIN IMMEDIATE" if write else "BEGIN"))
                yield self.transaction_type(db)
                if write:
                    await db.commit()
        except SQLAlchemyError as error:
            raise CanvasException(CanvasErrorCode.UNAVAILABLE) from error


class CanvasRepository(
    CanvasUnitOfWork[CanvasTransaction], CanvasRepositoryPort[CanvasTransaction]
):
    transaction_type = CanvasTransaction
