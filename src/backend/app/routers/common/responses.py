from datetime import datetime
from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.domain.community.board_policy import BoardAction, BoardMemberRole, BoardMemberStatus
from app.common.domain.community.canvas_fields import CanvasStatus, CanvasVisibility, as_utc
from app.routers.common.types import KeyboardShortcuts, UserRole

Item = TypeVar("Item")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageResponse(ResponseModel, Generic[Item]):
    items: list[Item]
    total: int
    page: int
    page_size: int


class UserResponse(ResponseModel):
    handle: str | None = None
    interests: list[str] = Field(default_factory=list)
    bio: str | None = None
    location: str | None = None
    has_password: bool = False
    id: int
    email: str
    name: str
    role: UserRole
    profile_image_url: str | None = None
    keyboard_shortcuts: KeyboardShortcuts | None = None
    oauth_providers: list[str] = Field(default_factory=list)
    is_verified: bool
    created_at: datetime


class VerificationCodeResponse(ResponseModel):
    expires_in: int
    retry_after: int


class MessageResponse(ResponseModel):
    message: str


class APIKeyResponse(ResponseModel):
    id: int
    name: str
    key_prefix: str
    created_at: datetime
    request_count: int
    last_used_at: datetime | None = None
    expires_at: datetime | None = None
    revoked_at: datetime | None = None


class BillingSetupResponse(ResponseModel):
    id: str
    url: str


class UserRoleStatsResponse(ResponseModel):
    total_users: int
    active_users: int
    admin_users: int
    manager_users: int = 0


class AdminUserResponse(ResponseModel):
    id: int
    email: str
    name: str
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime
    last_login_at: datetime | None
    login_providers: list[str]


class AdminUserListResponse(PageResponse[AdminUserResponse]):
    summary: UserRoleStatsResponse


class GradeSummary(BaseModel):
    id: UUID
    name: str
    rank: int
    is_default: bool


class MembershipSummary(BaseModel):
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID
    grade_name: str


class ShelfSummary(BaseModel):
    id: UUID
    slug: str
    name: str
    description: str
    icon: str
    purpose: Literal["general", "notice"]
    classification: Literal["manual"]
    sort_order: int
    is_default: bool
    capabilities: dict[BoardAction, bool]


class BoardMediaSummary(BaseModel):
    id: UUID
    content_type: Literal["image/webp"]
    byte_size: int
    width: int
    height: int
    frame_count: int
    created_at: datetime
    url: str


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str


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


class CanvasDocumentValidationErrorDetail(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class CanvasDocumentValidationErrorResponse(BaseModel):
    # Match FastAPI's validation envelope alongside the canvas_domain-specific Asset 422.
    detail: list[CanvasDocumentValidationErrorDetail]


class CanvasMetadataValidationErrorResponse(BaseModel):
    detail: list[CanvasDocumentValidationErrorDetail]


class CanvasFeedLocation(BaseModel):
    id: UUID
    slug: str
    name: str


class CanvasFeedItem(CanvasPublicationInfo):
    canvas: CanvasPublicationMetadata
    board: CanvasFeedLocation
    shelf: CanvasFeedLocation
    view: Literal["publication"] = "publication"
