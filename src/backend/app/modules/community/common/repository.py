"""Community storage ports. Each transaction retains its own lock and error policy."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, TypeVar
from uuid import UUID

from app.common.community.asset import CleanupClaim
from app.common.community.asset_keys import AssetNamespace
from app.common.community.board_media import BoardMediaSummary
from app.common.community.canvas_feed import CanvasFeedQuery, CanvasFeedRows
from app.common.community.canvas_list import CanvasListQuery
from app.common.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestUpdateForm,
)
from app.common.community.tag import (
    TagCatalogResponse,
    TagCreateForm,
    TagCreationResult,
    TagSearchQuery,
)

# 어댑터가 자신의 트랜잭션과 조회 결과를 바인딩한다. 저장소 계약은 ORM에 의존하지 않는다.
TransactionT = TypeVar("TransactionT", covariant=True)
BoardT = TypeVar("BoardT")
ResultT = TypeVar("ResultT", covariant=True)


class AssetRepository(Protocol[TransactionT]):
    def transaction(self, *, write: bool = True) -> AbstractAsyncContextManager[TransactionT]: ...
    async def upload_failed(
        self, asset_id: UUID, *, namespace: AssetNamespace = "canvas-assets"
    ) -> None: ...
    async def due(self, *, limit: int) -> list[UUID]: ...
    async def claim(
        self, job_id: UUID, fingerprint: str, location: dict | None = None
    ) -> CleanupClaim | None: ...
    async def finish(self, claim: CleanupClaim, *, error: str | None = None) -> bool: ...
    async def retry(self, job_id: UUID) -> bool: ...
    async def inventory(self, *, limit: int = 50) -> list[dict]: ...


class BoardRepository(Protocol[TransactionT, BoardT, ResultT]):
    def transaction(
        self,
        *,
        write: bool = True,
        create_slug: str | None = None,
        deleting: bool = False,
        snapshot: bool = False,
    ) -> AbstractAsyncContextManager[TransactionT]: ...
    async def list_visible(
        self,
        user_id: int | None,
        *,
        limit: int,
        q: str,
        interest_id: str | None,
        mine: bool,
        before: tuple[datetime, UUID] | None,
    ) -> tuple[
        list[BoardT], dict[UUID, list[str]], dict[UUID, dict[str, BoardMediaSummary]], bool
    ]: ...
    async def home_data(
        self, user_id: int | None, *, board_id: UUID | None = None, slug: str | None = None
    ) -> ResultT | None: ...


class BoardMediaRepository(Protocol[TransactionT]):
    def transaction(self, *, write: bool = True) -> AbstractAsyncContextManager[TransactionT]: ...
    async def upload_failed(self, asset_id: UUID) -> None: ...


class CanvasRepository(Protocol[TransactionT]):
    def transaction(self, *, write: bool = True) -> AbstractAsyncContextManager[TransactionT]: ...


class CommentRepository(Protocol[TransactionT]):
    def transaction(self, *, write: bool = True) -> AbstractAsyncContextManager[TransactionT]: ...


class CanvasFeedRepository(Protocol):
    async def read(
        self,
        user_id: int | None,
        query: CanvasFeedQuery,
        before: tuple[datetime, UUID] | None,
        *,
        subscribed: bool = False,
    ) -> CanvasFeedRows: ...


class CanvasListRepository(Protocol[ResultT]):
    async def read(
        self, user_id: int, query: CanvasListQuery, before: tuple[datetime, UUID] | None
    ) -> ResultT: ...


class CanvasStatsRepository(Protocol[TransactionT]):
    def transaction(self, *, write: bool = True) -> AbstractAsyncContextManager[TransactionT]: ...


class InterestRepository(Protocol):
    async def list_active(self) -> InterestCatalogResponse: ...
    async def create(self, form: InterestCreateForm) -> InterestAdminResponse: ...
    async def update(self, slug: str, form: InterestUpdateForm) -> InterestAdminResponse | None: ...
    async def list_admin(self) -> list[InterestAdminResponse]: ...


class TagRepository(Protocol):
    async def search(self, query: TagSearchQuery) -> TagCatalogResponse: ...
    async def get_or_create(self, user_id: int, form: TagCreateForm) -> TagCreationResult: ...
