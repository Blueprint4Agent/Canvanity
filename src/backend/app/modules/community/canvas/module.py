"""Draft ownership and metadata workflows; operational roles never grant draft access."""

from dataclasses import asdict, replace
from typing import get_args
from uuid import UUID

from app.common.community_errors import CanvasErrorCode
from app.common.domain.community.canvas_document import CanvasContent
from app.common.domain.community.canvas_fields import (
    CANVAS_PATCH_FIELDS,
    CanvasVisibility,
    validate_tag_ids,
)
from app.modules.community.canvas.interface import (
    CanvasDocumentResult,
    CanvasDocumentSaveResult,
    CanvasPublicationDocumentResult,
    CanvasPublicationMutationResult,
    CanvasPublicationResult,
)
from app.modules.community.common.domain.canvas import metadata, publication_info, utc_now
from app.modules.community.common.domain.canvas_access import CanvasAccessPolicy
from app.modules.community.common.domain.entity import Board, BoardMember, Canvas, CanvasPublication
from app.modules.community.common.exceptions import CanvasException
from app.modules.community.common.interface import (
    CanvasCapabilities,
    CanvasCreateCommand,
    CanvasDocumentSaveCommand,
    CanvasPatchCommand,
    CanvasPublicationMetadata,
    CanvasPublishCommand,
    CanvasResult,
    CanvasRevisionCommand,
    CanvasUnpublishCommand,
)
from app.modules.community.common.repository.canvas import CanvasRepository, CanvasTransaction

from .domain.text import CanvasSummary, CanvasTitle
from .interface import CanvasModule


def _validate_destination(form: CanvasCreateCommand | CanvasPatchCommand) -> None:
    creating = isinstance(form, CanvasCreateCommand)
    if (creating or form.shelf_id is not None) and not isinstance(form.shelf_id, UUID):
        raise CanvasException(CanvasErrorCode.INVALID_SHELF)
    if (creating or form.visibility is not None) and form.visibility not in get_args(
        CanvasVisibility
    ):
        raise ValueError("Invalid canvas visibility.")


class CanvasModuleImpl(CanvasModule):
    def __init__(
        self,
        access: CanvasAccessPolicy,
        repository: CanvasRepository,
    ):
        self.access = access
        self.repository = repository

    @staticmethod
    def _revision(canvas: Canvas, form: CanvasRevisionCommand) -> None:
        if canvas.revision != form.expected_revision:
            raise CanvasException(CanvasErrorCode.CONFLICT, {"current_revision": canvas.revision})

    def _expired(self, canvas: Canvas) -> bool:
        return self.access.trash_expired(canvas, at=utc_now())

    async def _response(
        self, tx: CanvasTransaction, board: Board, member: BoardMember, canvas: Canvas
    ) -> CanvasResult:
        document = await tx.document(canvas.id)
        if document is None:
            raise CanvasException(CanvasErrorCode.UNAVAILABLE)
        can_write = await self.access.can_write(tx, board, member, canvas.shelf_id)
        publication = await tx.publication(canvas.id)
        return CanvasResult(
            canvas=metadata(canvas, await tx.tags(canvas.id)),
            document_revision=document.revision,
            capabilities=self.access.capabilities(
                board, canvas, can_write=can_write, published=publication is not None, at=utc_now()
            ),
            publication_revision=await tx.publication_revision(canvas.id),
            publication=publication_info(publication) if publication else None,
        )

    async def create(self, user_id: int, board_id: UUID, form: CanvasCreateCommand) -> CanvasResult:
        _validate_destination(form)
        form = replace(
            form,
            title=CanvasTitle(form.title).value,
            summary=CanvasSummary(form.summary).value,
            tag_ids=validate_tag_ids(form.tag_ids),
        )
        async with self.repository.transaction() as tx:
            board, member = await self.access.board(tx, user_id, board_id, write=True)
            if board.status != "active" or member is None or member.status != "active":
                raise CanvasException(CanvasErrorCode.FORBIDDEN)
            await self.access.active_account(tx, user_id)
            await self.access.shelf(tx, board.id, form.shelf_id)
            await self.access.require_write(tx, board, member, form.shelf_id)
            canvas = await tx.create(board.id, user_id, form)
            result = await self._response(tx, board, member, canvas)
        return result

    async def get(
        self, user_id: int | None, canvas_id: UUID, *, view: str | None = None
    ) -> CanvasResult | CanvasPublicationResult:
        async with self.repository.transaction(write=False) as tx:
            context = await self.access.read_context(tx, user_id, canvas_id, view=view)
            board, member = context.board, context.member
            canvas, publication = context.canvas, context.publication
            if publication is not None:
                return CanvasPublicationResult(
                    **asdict(publication_info(publication)),
                    canvas=CanvasPublicationMetadata(
                        id=canvas.id,
                        board_id=canvas.board_id,
                        shelf_id=canvas.shelf_id,
                        author_id=canvas.author_id,
                        title=publication.title,
                        summary=publication.summary,
                        visibility=publication.visibility,
                        tags=await tx.publication_tags(canvas.id),
                    ),
                    capabilities=CanvasCapabilities(
                        read_document=True,
                        edit_metadata=False,
                        edit_document=False,
                        trash=False,
                        restore=False,
                    ),
                )
            return await self._response(tx, board, member, canvas)

    async def document(
        self, user_id: int | None, canvas_id: UUID, *, view: str | None = None
    ) -> CanvasDocumentResult | CanvasPublicationDocumentResult:
        async with self.repository.transaction(write=False) as tx:
            context = await self.access.read_context(tx, user_id, canvas_id, view=view)
            canvas, publication = context.canvas, context.publication
            if publication is not None:
                return CanvasPublicationDocumentResult(
                    **asdict(publication_info(publication)),
                    document=CanvasContent.model_validate(publication.document),
                    revision=publication.source_document_revision,
                )
            document = await tx.document(canvas.id)
            if document is None:
                raise CanvasException(CanvasErrorCode.UNAVAILABLE)
            return CanvasDocumentResult(
                document=CanvasContent.model_validate(document.document), revision=document.revision
            )

    @staticmethod
    async def _publication_result(
        tx: CanvasTransaction, canvas: Canvas, publication: CanvasPublication | None
    ) -> CanvasPublicationMutationResult:
        document = await tx.document(canvas.id)
        if document is None:
            raise CanvasException(CanvasErrorCode.UNAVAILABLE)
        return CanvasPublicationMutationResult(
            metadata_revision=canvas.revision,
            document_revision=document.revision,
            publication_revision=await tx.publication_revision(canvas.id),
            publication=publication_info(publication) if publication else None,
        )

    async def publish(
        self, user_id: int, canvas_id: UUID, form: CanvasPublishCommand
    ) -> CanvasPublicationMutationResult:
        async with self.repository.transaction() as tx:
            board, member, canvas = await self.access.context(tx, user_id, canvas_id, write=True)
            await self.access.require_write(tx, board, member, canvas.shelf_id)
            if canvas.status != "draft":
                raise CanvasException(CanvasErrorCode.INVALID_STATE)
            publication = await tx.publish(canvas, form)
            result = await self._publication_result(tx, canvas, publication)
        return result

    async def unpublish(
        self, user_id: int, canvas_id: UUID, form: CanvasUnpublishCommand
    ) -> CanvasPublicationMutationResult:
        async with self.repository.transaction() as tx:
            _, _, canvas = await self.access.context(tx, user_id, canvas_id, write=True)
            if canvas.status != "draft":
                raise CanvasException(CanvasErrorCode.INVALID_STATE)
            await tx.check_publication_revision(canvas.id, form.expected_publication_revision)
            await tx.unpublish(canvas)
            result = await self._publication_result(tx, canvas, None)
        return result

    async def change(self, user_id: int, canvas_id: UUID, form: CanvasPatchCommand) -> CanvasResult:
        if all(getattr(form, field) is None for field in CANVAS_PATCH_FIELDS):
            raise ValueError("Provide at least one canvas metadata field to change.")
        _validate_destination(form)
        form = replace(
            form,
            title=CanvasTitle(form.title).value if form.title is not None else None,
            summary=CanvasSummary(form.summary).value if form.summary is not None else None,
            tag_ids=validate_tag_ids(form.tag_ids) if form.tag_ids is not None else None,
        )
        async with self.repository.transaction() as tx:
            board, member, canvas = await self.access.context(tx, user_id, canvas_id, write=True)
            await self.access.require_write(tx, board, member, canvas.shelf_id)
            if form.shelf_id is not None and form.shelf_id != canvas.shelf_id:
                await self.access.shelf(tx, board.id, form.shelf_id)
                await self.access.require_write(tx, board, member, form.shelf_id)
            self._revision(canvas, form)
            if canvas.status != "draft":
                raise CanvasException(CanvasErrorCode.INVALID_STATE)
            await tx.patch(canvas, form)
            result = await self._response(tx, board, member, canvas)
        return result

    async def save_document(
        self, user_id: int, canvas_id: UUID, form: CanvasDocumentSaveCommand
    ) -> CanvasDocumentSaveResult:
        async with self.repository.transaction() as tx:
            board, member, canvas = await self.access.context(tx, user_id, canvas_id, write=True)
            await self.access.require_write(tx, board, member, canvas.shelf_id)
            if canvas.status != "draft":
                raise CanvasException(CanvasErrorCode.INVALID_STATE)
            revision = await tx.save_document(canvas, form)
        return CanvasDocumentSaveResult(revision=revision)

    async def trash(self, user_id: int, canvas_id: UUID, form: CanvasRevisionCommand) -> int:
        async with self.repository.transaction() as tx:
            _, _, canvas = await self.access.context(tx, user_id, canvas_id, write=True)
            self._revision(canvas, form)
            await tx.trash(canvas)
            revision = canvas.revision
        return revision

    async def restore(
        self, user_id: int, canvas_id: UUID, form: CanvasRevisionCommand
    ) -> CanvasResult:
        async with self.repository.transaction() as tx:
            board, member, canvas = await self.access.context(tx, user_id, canvas_id, write=True)
            await self.access.require_write(tx, board, member, canvas.shelf_id)
            self._revision(canvas, form)
            if self._expired(canvas):
                raise CanvasException(CanvasErrorCode.RESTORE_EXPIRED)
            await tx.restore(canvas)
            result = await self._response(tx, board, member, canvas)
        return result
