from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.common.domain.community import canvas as domain
from app.common.domain.community.canvas import (
    CANVAS_PATCH_FIELDS,
    MAX_CANVAS_REVISION,
    CanvasStatus,
    CanvasVisibility,
    as_utc,
)
from app.common.domain.community.canvas_document import CanvasContent
from app.common.domain.community.tag import MAX_CANVAS_TAGS
from app.routers.common.tag import TagResponse


class CanvasLikeResponse(BaseModel):
    count: int = Field(ge=0)
    liked: bool


class CanvasTagFields(BaseModel):
    tag_ids: list[UUID] = Field(default_factory=list, max_length=MAX_CANVAS_TAGS)

    @field_validator("tag_ids")
    @classmethod
    def unique_tag_ids(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("Canvas tag IDs must be unique.")
        return value


class CanvasCreateForm(CanvasTagFields):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    shelf_id: UUID
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=500)
    visibility: CanvasVisibility = "members"

    def to_domain(self) -> domain.CanvasCreateForm:
        return domain.CanvasCreateForm(
            shelf_id=self.shelf_id,
            title=self.title,
            summary=self.summary,
            visibility=self.visibility,
            tag_ids=self.tag_ids,
        )


class CanvasRevisionForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0, le=MAX_CANVAS_REVISION, strict=True)

    def to_domain(self) -> domain.CanvasRevisionForm:
        return domain.CanvasRevisionForm(expected_revision=self.expected_revision)


class CanvasDocumentSaveForm(CanvasRevisionForm):
    """Expected revision belongs to the draft document, independently of metadata."""

    document: CanvasContent

    def to_domain(self) -> domain.CanvasDocumentSaveForm:
        return domain.CanvasDocumentSaveForm(
            expected_revision=self.expected_revision, document=self.document
        )


class CanvasUnpublishForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_publication_revision: int = Field(ge=0, le=MAX_CANVAS_REVISION, strict=True)

    def to_domain(self) -> domain.CanvasUnpublishForm:
        return domain.CanvasUnpublishForm(
            expected_publication_revision=self.expected_publication_revision
        )


class CanvasPublishForm(CanvasUnpublishForm):
    expected_metadata_revision: int = Field(ge=0, le=MAX_CANVAS_REVISION, strict=True)
    expected_document_revision: int = Field(ge=0, le=MAX_CANVAS_REVISION, strict=True)

    def to_domain(self) -> domain.CanvasPublishForm:
        return domain.CanvasPublishForm(
            expected_metadata_revision=self.expected_metadata_revision,
            expected_document_revision=self.expected_document_revision,
            expected_publication_revision=self.expected_publication_revision,
        )


def _patch_schema(schema: dict) -> None:
    for field in CANVAS_PATCH_FIELDS:
        schema["properties"][field].pop("default", None)
    schema["allOf"] = [{"anyOf": [{"required": [field]} for field in CANVAS_PATCH_FIELDS]}]


class CanvasPatchForm(CanvasRevisionForm, CanvasTagFields):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, json_schema_extra=_patch_schema
    )
    title: str = Field(default=None, min_length=1, max_length=200)
    summary: str = Field(default=None, max_length=500)
    shelf_id: UUID = None
    visibility: CanvasVisibility = None

    @model_validator(mode="after")
    def at_least_one_change(self):
        if not self.model_fields_set.intersection(CANVAS_PATCH_FIELDS):
            raise ValueError("Provide at least one canvas metadata field to change.")
        return self

    def to_domain(self) -> domain.CanvasPatchForm:
        return domain.CanvasPatchForm(
            expected_revision=self.expected_revision,
            title=self.title,
            summary=self.summary,
            shelf_id=self.shelf_id,
            visibility=self.visibility,
            tag_ids=self.tag_ids if "tag_ids" in self.model_fields_set else None,
        )


class CanvasMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)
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
    tags: list[TagResponse] = Field(default_factory=list)

    @field_validator("created_at", "updated_at", "trashed_at")
    @classmethod
    def utc_datetimes(cls, value: datetime | None) -> datetime | None:
        return as_utc(value) if value is not None else None


class CanvasCapabilities(BaseModel):
    read_document: bool
    edit_metadata: bool
    edit_document: bool
    trash: bool
    restore: bool
    publish: bool = False
    unpublish: bool = False


class CanvasPublicationInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    publication_revision: int
    source_metadata_revision: int
    source_document_revision: int
    published_at: datetime

    @field_validator("published_at")
    @classmethod
    def utc_published_at(cls, value: datetime) -> datetime:
        return as_utc(value)


class CanvasResponse(BaseModel):
    canvas: CanvasMetadata
    document_revision: int
    view: Literal["draft"] = "draft"
    capabilities: CanvasCapabilities
    publication_revision: int = 0
    publication: CanvasPublicationInfo | None = None


class CanvasPublicationMetadata(BaseModel):
    id: UUID
    board_id: UUID
    shelf_id: UUID
    author_id: int | None
    title: str
    summary: str
    visibility: CanvasVisibility
    status: Literal["published"] = "published"
    tags: list[TagResponse]


class CanvasPublicationResponse(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    view: Literal["publication"] = "publication"
    capabilities: CanvasCapabilities


class CanvasPublicationDocumentResponse(CanvasPublicationInfo):
    document: CanvasContent
    revision: int
    view: Literal["publication"] = "publication"


class CanvasPublicationMutationResponse(BaseModel):
    metadata_revision: int
    document_revision: int
    publication_revision: int
    publication: CanvasPublicationInfo | None


class CanvasDocumentResponse(BaseModel):
    document: CanvasContent
    revision: int
    view: Literal["draft"] = "draft"


class CanvasDocumentSaveResponse(BaseModel):
    revision: int
    view: Literal["draft"] = "draft"


class CanvasDocumentValidationErrorDetail(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class CanvasDocumentValidationErrorResponse(BaseModel):
    # Match FastAPI's validation envelope alongside the domain-specific Asset 422.
    detail: list[CanvasDocumentValidationErrorDetail]


class CanvasMetadataValidationErrorResponse(BaseModel):
    detail: list[CanvasDocumentValidationErrorDetail]
