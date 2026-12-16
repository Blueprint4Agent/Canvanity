from dataclasses import dataclass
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
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.canvas.interface import (
    CanvasCommentModule,
    CanvasFeedModule,
    CanvasLikeModule,
    CanvasListModule,
    CanvasModule,
    CanvasStatsModule,
)

from .result import Result


@dataclass(frozen=True, slots=True)
class GetCanvasStatsInput(BaseInput):
    user_id: int | None
    canvas_id: UUID


class GetCanvasStats(BaseUseCase[GetCanvasStatsInput, Result[CanvasStatsResponse]]):
    def __init__(self, module: CanvasStatsModule):
        self._module = module

    async def execute(self, data: GetCanvasStatsInput) -> Result[CanvasStatsResponse]:
        return Result(await self._module.get(data.user_id, data.canvas_id))


@dataclass(frozen=True, slots=True)
class RecordCanvasViewInput(BaseInput):
    user_id: int
    canvas_id: UUID


class RecordCanvasView(BaseUseCase[RecordCanvasViewInput, Result[CanvasViewResponse]]):
    def __init__(self, module: CanvasStatsModule):
        self._module = module

    async def execute(self, data: RecordCanvasViewInput) -> Result[CanvasViewResponse]:
        return Result(await self._module.record(data.user_id, data.canvas_id))


@dataclass(frozen=True, slots=True)
class ListCanvasCommentsInput(BaseInput):
    user_id: int | None
    canvas_id: UUID
    query: CommentQuery


class ListCanvasComments(BaseUseCase[ListCanvasCommentsInput, Result[CommentPage]]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: ListCanvasCommentsInput) -> Result[CommentPage]:
        return Result(await self._module.list(data.user_id, data.canvas_id, data.query))


@dataclass(frozen=True, slots=True)
class CreateCanvasCommentInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CommentCreateForm


class CreateCanvasComment(BaseUseCase[CreateCanvasCommentInput, Result[CommentResponse]]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: CreateCanvasCommentInput) -> Result[CommentResponse]:
        return Result(await self._module.create(data.user_id, data.canvas_id, data.form))


@dataclass(frozen=True, slots=True)
class GetCanvasCommentInput(BaseInput):
    user_id: int | None
    canvas_id: UUID
    comment_id: UUID


class GetCanvasComment(BaseUseCase[GetCanvasCommentInput, Result[CommentResponse]]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: GetCanvasCommentInput) -> Result[CommentResponse]:
        return Result(await self._module.get(data.user_id, data.canvas_id, data.comment_id))


@dataclass(frozen=True, slots=True)
class ChangeCanvasCommentInput(BaseInput):
    user_id: int
    canvas_id: UUID
    comment_id: UUID
    form: CommentPatchForm | CommentRevisionForm
    delete: bool = False


class ChangeCanvasComment(BaseUseCase[ChangeCanvasCommentInput, Result[CommentResponse]]):
    def __init__(self, module: CanvasCommentModule):
        self._module = module

    async def execute(self, data: ChangeCanvasCommentInput) -> Result[CommentResponse]:
        return Result(
            await self._module.change(
                data.user_id, data.canvas_id, data.comment_id, data.form, delete=data.delete
            )
        )


@dataclass(frozen=True, slots=True)
class GetCanvasLikeInput(BaseInput):
    user_id: int | None
    canvas_id: UUID


class GetCanvasLike(BaseUseCase[GetCanvasLikeInput, Result[CanvasLikeResponse]]):
    def __init__(self, module: CanvasLikeModule):
        self._module = module

    async def execute(self, data: GetCanvasLikeInput) -> Result[CanvasLikeResponse]:
        return Result(await self._module.get(data.user_id, data.canvas_id))


@dataclass(frozen=True, slots=True)
class SetCanvasLikeInput(BaseInput):
    user_id: int
    canvas_id: UUID
    liked: bool


class SetCanvasLike(BaseUseCase[SetCanvasLikeInput, Result[CanvasLikeResponse]]):
    def __init__(self, module: CanvasLikeModule):
        self._module = module

    async def execute(self, data: SetCanvasLikeInput) -> Result[CanvasLikeResponse]:
        return Result(await self._module.set(data.user_id, data.canvas_id, liked=data.liked))


@dataclass(frozen=True, slots=True)
class ListMyCanvasesInput(BaseInput):
    user_id: int
    query: CanvasListQuery


class ListMyCanvases(BaseUseCase[ListMyCanvasesInput, Result[CanvasListResponse]]):
    def __init__(self, module: CanvasListModule):
        self._module = module

    async def execute(self, data: ListMyCanvasesInput) -> Result[CanvasListResponse]:
        return Result(await self._module.list(data.user_id, data.query))


@dataclass(frozen=True, slots=True)
class ListCanvasFeedInput(BaseInput):
    user_id: int | None
    query: CanvasFeedQuery
    scope: str
    subscribed: bool = False


class ListCanvasFeed(BaseUseCase[ListCanvasFeedInput, Result[CanvasFeedResponse]]):
    def __init__(self, module: CanvasFeedModule):
        self._module = module

    async def execute(self, data: ListCanvasFeedInput) -> Result[CanvasFeedResponse]:
        return Result(
            await self._module.list(
                data.user_id, data.query, scope=data.scope, subscribed=data.subscribed
            )
        )


@dataclass(frozen=True, slots=True)
class CreateCanvasInput(BaseInput):
    user_id: int
    board_id: UUID
    form: CanvasCreateForm


class CreateCanvas(BaseUseCase[CreateCanvasInput, Result[CanvasResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: CreateCanvasInput) -> Result[CanvasResponse]:
        return Result(await self._module.create(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class GetCanvasInput(BaseInput):
    user_id: int | None
    canvas_id: UUID
    view: str | None = None


class GetCanvas(BaseUseCase[GetCanvasInput, Result[CanvasResponse | CanvasPublicationResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(
        self, data: GetCanvasInput
    ) -> Result[CanvasResponse | CanvasPublicationResponse]:
        return Result(await self._module.get(data.user_id, data.canvas_id, view=data.view))


@dataclass(frozen=True, slots=True)
class GetCanvasDocumentInput(BaseInput):
    user_id: int | None
    canvas_id: UUID
    view: str | None = None


class GetCanvasDocument(
    BaseUseCase[
        GetCanvasDocumentInput, Result[CanvasDocumentResponse | CanvasPublicationDocumentResponse]
    ]
):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(
        self, data: GetCanvasDocumentInput
    ) -> Result[CanvasDocumentResponse | CanvasPublicationDocumentResponse]:
        return Result(await self._module.document(data.user_id, data.canvas_id, view=data.view))


@dataclass(frozen=True, slots=True)
class PublishCanvasInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasPublishForm


class PublishCanvas(BaseUseCase[PublishCanvasInput, Result[CanvasPublicationMutationResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: PublishCanvasInput) -> Result[CanvasPublicationMutationResponse]:
        return Result(await self._module.publish(data.user_id, data.canvas_id, data.form))


@dataclass(frozen=True, slots=True)
class UnpublishCanvasInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasUnpublishForm


class UnpublishCanvas(BaseUseCase[UnpublishCanvasInput, Result[CanvasPublicationMutationResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(
        self, data: UnpublishCanvasInput
    ) -> Result[CanvasPublicationMutationResponse]:
        return Result(await self._module.unpublish(data.user_id, data.canvas_id, data.form))


@dataclass(frozen=True, slots=True)
class SaveCanvasDocumentInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasDocumentSaveForm


class SaveCanvasDocument(BaseUseCase[SaveCanvasDocumentInput, Result[CanvasDocumentSaveResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: SaveCanvasDocumentInput) -> Result[CanvasDocumentSaveResponse]:
        return Result(await self._module.save_document(data.user_id, data.canvas_id, data.form))


@dataclass(frozen=True, slots=True)
class ChangeCanvasInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasPatchForm


class ChangeCanvas(BaseUseCase[ChangeCanvasInput, Result[CanvasResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: ChangeCanvasInput) -> Result[CanvasResponse]:
        return Result(await self._module.change(data.user_id, data.canvas_id, data.form))


@dataclass(frozen=True, slots=True)
class TrashCanvasInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasRevisionForm


class TrashCanvas(BaseUseCase[TrashCanvasInput, Result[int]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: TrashCanvasInput) -> Result[int]:
        return Result(await self._module.trash(data.user_id, data.canvas_id, data.form))


@dataclass(frozen=True, slots=True)
class RestoreCanvasInput(BaseInput):
    user_id: int
    canvas_id: UUID
    form: CanvasRevisionForm


class RestoreCanvas(BaseUseCase[RestoreCanvasInput, Result[CanvasResponse]]):
    def __init__(self, module: CanvasModule):
        self._module = module

    async def execute(self, data: RestoreCanvasInput) -> Result[CanvasResponse]:
        return Result(await self._module.restore(data.user_id, data.canvas_id, data.form))
