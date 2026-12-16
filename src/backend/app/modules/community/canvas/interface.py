from typing import Protocol
from uuid import UUID

from app.common.community.canvas import (
    CanvasCreateForm,
    CanvasDocumentResponse,
    CanvasDocumentSaveForm,
    CanvasDocumentSaveResponse,
    CanvasLikeResponse,
    CanvasPatchForm,
    CanvasPublicationDocumentResponse,
    CanvasPublicationMutationResponse,
    CanvasPublicationResponse,
    CanvasPublishForm,
    CanvasResponse,
    CanvasRevisionForm,
    CanvasUnpublishForm,
)
from app.common.community.canvas_comment import (
    CommentCreateForm,
    CommentPage,
    CommentPatchForm,
    CommentQuery,
    CommentResponse,
    CommentRevisionForm,
)
from app.common.community.canvas_feed import CanvasFeedQuery, CanvasFeedResponse
from app.common.community.canvas_list import (
    CanvasListQuery,
    CanvasListResponse,
)
from app.common.community.canvas_stats import CanvasStatsResponse, CanvasViewResponse


class CanvasListModule(Protocol):
    async def list(self, user_id: int, query: CanvasListQuery) -> CanvasListResponse: ...


class CanvasStatsModule(Protocol):
    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasStatsResponse: ...
    async def record(self, user_id: int, canvas_id: UUID) -> CanvasViewResponse: ...


class CanvasLikeModule(Protocol):
    async def get(self, user_id: int | None, canvas_id: UUID) -> CanvasLikeResponse: ...
    async def set(self, user_id: int, canvas_id: UUID, *, liked: bool) -> CanvasLikeResponse: ...


class CanvasFeedModule(Protocol):
    async def list(
        self, user_id: int | None, query: CanvasFeedQuery, *, scope: str, subscribed: bool = False
    ) -> CanvasFeedResponse: ...


class CanvasCommentModule(Protocol):
    async def list(
        self, user_id: int | None, canvas_id: UUID, query: CommentQuery
    ) -> CommentPage: ...
    async def get(
        self, user_id: int | None, canvas_id: UUID, comment_id: UUID
    ) -> CommentResponse: ...
    async def create(
        self, user_id: int, canvas_id: UUID, form: CommentCreateForm
    ) -> CommentResponse: ...
    async def change(
        self,
        user_id: int,
        canvas_id: UUID,
        comment_id: UUID,
        form: CommentPatchForm | CommentRevisionForm,
        *,
        delete: bool = False,
    ) -> CommentResponse: ...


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
