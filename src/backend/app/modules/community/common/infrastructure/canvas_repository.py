from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import (
    ValidationError,
)
from sqlalchemy import (
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.common.community_errors import CanvasErrorCode
from app.common.domain.community.canvas_document import CanvasContent, CanvasImageNode
from app.common.domain.community.canvas_fields import CANVAS_FIELDS
from app.common.domain.community.values import MAX_CANVAS_REVISION
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.domain.canvas import utc_now
from app.modules.community.common.exceptions import CanvasException
from app.modules.community.common.infrastructure.board_repository import BoardTransaction
from app.modules.community.common.infrastructure.schema import (
    Canvas,
    CanvasDocument,
    CanvasLike,
    CanvasPublication,
    CanvasPublicationCounter,
    CanvasPublicationTag,
    Shelf,
)
from app.modules.community.common.infrastructure.tag_repository import TagTransaction
from app.modules.community.common.interface import (
    CanvasCreateCommand,
    CanvasDocumentSaveCommand,
    CanvasLikeResult,
    CanvasPatchCommand,
    CanvasPublishCommand,
    TagResult,
)
from app.modules.community.common.repository.canvas import CanvasRepository as CanvasRepositoryPort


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

    async def tags(self, canvas_id: UUID) -> list[TagResult]:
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

    async def like_state(self, canvas_id: UUID, user_id: int | None) -> CanvasLikeResult:
        count = await self._db.scalar(
            select(func.count()).select_from(CanvasLike).where(CanvasLike.canvas_id == canvas_id)
        )
        liked = (
            user_id is not None and await self._db.get(CanvasLike, (canvas_id, user_id)) is not None
        )
        return CanvasLikeResult(count=count, liked=liked)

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

    async def publication_tags(self, canvas_id: UUID) -> list[TagResult]:
        rows = (
            await self._db.scalars(
                select(CanvasPublicationTag)
                .where(CanvasPublicationTag.canvas_id == canvas_id)
                .order_by(CanvasPublicationTag.position)
            )
        ).all()
        return [TagResult(id=row.tag_id, name=row.name) for row in rows]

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

    async def publish(self, canvas: Canvas, form: CanvasPublishCommand) -> CanvasPublication:
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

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
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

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

    async def save_document(self, canvas: Canvas, form: CanvasDocumentSaveCommand) -> int:
        # Same-session composition avoids a second transaction and circular initialization.
        from app.modules.community.common.infrastructure.asset_repository import AssetTransaction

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

    async def create(self, board_id: UUID, user_id: int, form: CanvasCreateCommand) -> Canvas:
        canvas = Canvas(
            board_id=board_id,
            author_id=user_id,
            shelf_id=form.shelf_id,
            title=form.title,
            summary=form.summary,
            visibility=form.visibility,
        )
        self._db.add(canvas)
        await self._db.flush()
        self._db.add(
            CanvasDocument(canvas_id=canvas.id, document=CanvasContent().model_dump(mode="json"))
        )
        await self._db.flush()
        await TagTransaction(self._db).replace_canvas_tags(canvas.id, form.tag_ids)
        return canvas

    async def patch(self, canvas: Canvas, form: CanvasPatchCommand) -> None:
        changes = {
            key: getattr(form, key)
            for key in CANVAS_FIELDS
            if getattr(form, key) is not None
            if getattr(canvas, key) != getattr(form, key)
        }
        tags_changed = form.tag_ids is not None and await TagTransaction(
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


class CanvasRepository(CanvasUnitOfWork[CanvasTransaction], CanvasRepositoryPort):
    transaction_type = CanvasTransaction
