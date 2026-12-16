from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from app.common.domain.community.canvas_document import CanvasContent
from app.common.domain.community.tag import TagResponse

MAX_CANVAS_REVISION = 2**63 - 1
CANVAS_TRASH_RETENTION_DAYS = 30
CANVAS_FIELDS = ("title", "summary", "shelf_id", "visibility")
CANVAS_PATCH_FIELDS = (*CANVAS_FIELDS, "tag_ids")
CanvasStatus = Literal["draft", "trashed"]
CanvasVisibility = Literal["public", "members"]


def utc_now() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasLikeResponse:
    count: int
    liked: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasTagFields:
    tag_ids: list[UUID] = field(default_factory=list)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasCreateForm(CanvasTagFields):
    shelf_id: UUID
    title: str
    summary: str = ""
    visibility: CanvasVisibility = "members"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasRevisionForm:
    expected_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasDocumentSaveForm(CanvasRevisionForm):
    document: CanvasContent


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasUnpublishForm:
    expected_publication_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublishForm(CanvasUnpublishForm):
    expected_metadata_revision: int
    expected_document_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPatchForm(CanvasRevisionForm):
    title: str | None = None
    summary: str | None = None
    shelf_id: UUID | None = None
    visibility: CanvasVisibility | None = None
    tag_ids: list[UUID] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasMetadata:
    id: UUID
    board_id: UUID
    shelf_id: UUID
    author_id: int | None
    title: str
    summary: str
    visibility: CanvasVisibility
    status: CanvasStatus
    revision: int
    trashed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    tags: list[TagResponse] = field(default_factory=list)


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasCapabilities:
    read_document: bool
    edit_metadata: bool
    edit_document: bool
    trash: bool
    restore: bool
    publish: bool = False
    unpublish: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationInfo:
    publication_revision: int
    source_metadata_revision: int
    source_document_revision: int
    published_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasResponse:
    canvas: CanvasMetadata
    document_revision: int
    view: Literal["draft"] = "draft"
    capabilities: CanvasCapabilities
    publication_revision: int = 0
    publication: CanvasPublicationInfo | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationMetadata:
    id: UUID
    board_id: UUID
    shelf_id: UUID
    author_id: int | None
    title: str
    summary: str
    visibility: CanvasVisibility
    status: Literal["published"] = "published"
    tags: list[TagResponse]


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationResponse(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    view: Literal["publication"] = "publication"
    capabilities: CanvasCapabilities


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationDocumentResponse(CanvasPublicationInfo):
    document: CanvasContent
    revision: int
    view: Literal["publication"] = "publication"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasPublicationMutationResponse:
    metadata_revision: int
    document_revision: int
    publication_revision: int
    publication: CanvasPublicationInfo | None


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasDocumentResponse:
    document: CanvasContent
    revision: int
    view: Literal["draft"] = "draft"


@dataclass(frozen=True, slots=True, kw_only=True)
class CanvasDocumentSaveResponse:
    revision: int
    view: Literal["draft"] = "draft"
