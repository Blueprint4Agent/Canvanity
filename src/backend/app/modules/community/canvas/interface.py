from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from app.common.domain.community.canvas_document import CanvasContent
from app.modules.community.common.interface import (
    CanvasCapabilities,
    CanvasCreateCommand,
    CanvasDocumentSaveCommand,
    CanvasPatchCommand,
    CanvasPublicationInfo,
    CanvasPublicationMetadata,
    CanvasPublishCommand,
    CanvasResult,
    CanvasRevisionCommand,
    CanvasUnpublishCommand,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationResult(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    view: Literal["publication"] = "publication"
    capabilities: CanvasCapabilities


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationDocumentResult(CanvasPublicationInfo):
    document: CanvasContent
    revision: int
    view: Literal["publication"] = "publication"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationMutationResult:
    metadata_revision: int
    document_revision: int
    publication_revision: int
    publication: CanvasPublicationInfo | None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasDocumentResult:
    document: CanvasContent
    revision: int
    view: Literal["draft"] = "draft"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasDocumentSaveResult:
    revision: int
    view: Literal["draft"] = "draft"


class CanvasModule(Protocol):
    async def create(
        self, user_id: int, board_id: UUID, form: CanvasCreateCommand
    ) -> CanvasResult: ...
    async def get(
        self, user_id: int | None, canvas_id: UUID, *, view: str | None = None
    ) -> CanvasResult | CanvasPublicationResult: ...
    async def document(
        self, user_id: int | None, canvas_id: UUID, *, view: str | None = None
    ) -> CanvasDocumentResult | CanvasPublicationDocumentResult: ...
    async def publish(
        self, user_id: int, canvas_id: UUID, form: CanvasPublishCommand
    ) -> CanvasPublicationMutationResult: ...
    async def unpublish(
        self, user_id: int, canvas_id: UUID, form: CanvasUnpublishCommand
    ) -> CanvasPublicationMutationResult: ...
    async def change(
        self, user_id: int, canvas_id: UUID, form: CanvasPatchCommand
    ) -> CanvasResult: ...
    async def save_document(
        self, user_id: int, canvas_id: UUID, form: CanvasDocumentSaveCommand
    ) -> CanvasDocumentSaveResult: ...
    async def trash(self, user_id: int, canvas_id: UUID, form: CanvasRevisionCommand) -> int: ...
    async def restore(
        self, user_id: int, canvas_id: UUID, form: CanvasRevisionCommand
    ) -> CanvasResult: ...
