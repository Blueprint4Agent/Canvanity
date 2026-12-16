from typing import Protocol
from uuid import UUID

from app.common.domain.community.canvas import (
    CanvasCreateForm,
    CanvasDocumentResponse,
    CanvasDocumentSaveForm,
    CanvasDocumentSaveResponse,
    CanvasPatchForm,
    CanvasPublicationDocumentResponse,
    CanvasPublicationMutationResponse,
    CanvasPublicationResponse,
    CanvasPublishForm,
    CanvasResponse,
    CanvasRevisionForm,
    CanvasUnpublishForm,
)


class CanvasModule(Protocol):
    async def create(
        self, user_id: int, board_id: UUID, form: CanvasCreateForm
    ) -> CanvasResponse: ...
    async def get(
        self, user_id: int | None, canvas_id: UUID, *, view: str | None = None
    ) -> CanvasResponse | CanvasPublicationResponse: ...
    async def document(
        self, user_id: int | None, canvas_id: UUID, *, view: str | None = None
    ) -> CanvasDocumentResponse | CanvasPublicationDocumentResponse: ...
    async def publish(
        self, user_id: int, canvas_id: UUID, form: CanvasPublishForm
    ) -> CanvasPublicationMutationResponse: ...
    async def unpublish(
        self, user_id: int, canvas_id: UUID, form: CanvasUnpublishForm
    ) -> CanvasPublicationMutationResponse: ...
    async def change(
        self, user_id: int, canvas_id: UUID, form: CanvasPatchForm
    ) -> CanvasResponse: ...
    async def save_document(
        self, user_id: int, canvas_id: UUID, form: CanvasDocumentSaveForm
    ) -> CanvasDocumentSaveResponse: ...
    async def trash(self, user_id: int, canvas_id: UUID, form: CanvasRevisionForm) -> int: ...
    async def restore(
        self, user_id: int, canvas_id: UUID, form: CanvasRevisionForm
    ) -> CanvasResponse: ...
