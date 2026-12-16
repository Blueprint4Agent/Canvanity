"""Shared current author/Board policy and lock ordering for Canvas resources."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from app.common.community_errors import AuthErrorCode, BoardErrorCode, CanvasErrorCode
from app.common.domain.community.board_policy import BoardAction
from app.common.domain.community.canvas_fields import as_utc
from app.modules.community.common.domain.canvas import CANVAS_TRASH_RETENTION_DAYS, utc_now
from app.modules.community.common.exceptions import AuthException, BoardException, CanvasException
from app.modules.community.common.interface import CanvasCapabilities

from .board_permission import BoardPermissionPolicy
from .entity import (
    Board,
    BoardMember,
    BoardMemberGrade,
    BoardPolicy,
    Canvas,
    CanvasPublication,
    Shelf,
    ShelfPolicy,
)


class BoardAccessReader(Protocol):
    async def locked_board(self, board_id: UUID) -> Board | None: ...
    async def read_board(self, board_id: UUID, *, locked: bool = False) -> Board | None: ...
    async def member(self, board_id: UUID, user_id: int) -> BoardMember | None: ...
    async def lock_active_user(self, user_id: int) -> bool: ...
    async def grades(self, board_id: UUID) -> Sequence[BoardMemberGrade]: ...
    async def policy_rows(
        self, board_id: UUID
    ) -> tuple[Mapping[str, BoardPolicy], Mapping[tuple[UUID, str], ShelfPolicy]]: ...


class CanvasAccessReader(Protocol):
    """Read current access data in the caller's transaction."""

    @property
    def board(self) -> BoardAccessReader: ...
    async def board_id(self, canvas_id: UUID) -> UUID | None: ...
    async def canvas(
        self, canvas_id: UUID, *, locked: bool = False, shared: bool = False
    ) -> Canvas | None: ...
    async def publication(
        self, canvas_id: UUID, *, metadata_only: bool = False
    ) -> CanvasPublication | None: ...
    async def shelf(self, board_id: UUID, shelf_id: UUID) -> Shelf | None: ...


@dataclass(frozen=True)
class CanvasReadContext:
    """Current read result; publication actions belong to this transaction only."""

    board: Board
    member: BoardMember | None
    canvas: Canvas
    publication: CanvasPublication | None
    actions: dict[BoardAction, bool] = field(default_factory=dict)


def _require_author(canvas: Canvas, member: BoardMember | None, user_id: int | None) -> BoardMember:
    if (
        user_id is None
        or canvas.author_id != user_id
        or member is None
        or member.status != "active"
    ):
        raise CanvasException(CanvasErrorCode.NOT_FOUND)
    return member


def _require_publication(
    canvas: Canvas, publication: CanvasPublication | None, member: BoardMember | None
) -> CanvasPublication:
    if canvas.status != "draft" or publication is None:
        raise CanvasException(CanvasErrorCode.NOT_FOUND)
    if "members" in (canvas.visibility, publication.visibility) and (
        member is None or member.status != "active"
    ):
        raise CanvasException(CanvasErrorCode.NOT_FOUND)
    return publication


class CanvasAccessPolicy(Protocol):
    permissions: BoardPermissionPolicy

    def trash_expires_at(self, canvas: Canvas) -> datetime | None: ...
    def trash_expired(self, canvas: Canvas, *, at: datetime | None = None) -> bool: ...
    def capabilities(
        self,
        board: Board,
        canvas: Canvas,
        *,
        can_write: bool,
        published: bool,
        at: datetime | None = None,
    ) -> CanvasCapabilities: ...
    async def board(
        self,
        tx: CanvasAccessReader,
        user_id: int | None,
        board_id: UUID,
        *,
        write: bool,
        read_lock: bool = False,
    ) -> tuple[Board, BoardMember | None]: ...
    async def active_account(self, tx: CanvasAccessReader, user_id: int) -> None: ...
    async def context(
        self, tx: CanvasAccessReader, user_id: int, canvas_id: UUID, *, write: bool = False
    ) -> tuple[Board, BoardMember, Canvas]: ...
    async def read_context(
        self,
        tx: CanvasAccessReader,
        user_id: int | None,
        canvas_id: UUID,
        *,
        view: str | None = None,
        write: bool = False,
        metadata_only: bool = False,
    ) -> CanvasReadContext: ...
    async def can_write(
        self, tx: CanvasAccessReader, board: Board, member: BoardMember, shelf_id: UUID
    ) -> bool: ...
    async def require_write(
        self, tx: CanvasAccessReader, board: Board, member: BoardMember, shelf_id: UUID
    ) -> None: ...
    async def shelf(self, tx: CanvasAccessReader, board_id: UUID, shelf_id: UUID) -> Shelf: ...


class CanvasAccess(CanvasAccessPolicy):
    def __init__(self, permissions: BoardPermissionPolicy):
        self.permissions = permissions

    @staticmethod
    def trash_expires_at(canvas: Canvas) -> datetime | None:
        return (
            as_utc(canvas.trashed_at) + timedelta(days=CANVAS_TRASH_RETENTION_DAYS)
            if canvas.trashed_at is not None
            else None
        )

    @classmethod
    def trash_expired(cls, canvas: Canvas, *, at: datetime | None = None) -> bool:
        expires = cls.trash_expires_at(canvas)
        return expires is not None and (at if at is not None else utc_now()) >= expires

    @classmethod
    def capabilities(
        cls,
        board: Board,
        canvas: Canvas,
        *,
        can_write: bool,
        published: bool,
        at: datetime | None = None,
    ) -> CanvasCapabilities:
        """Author read is established before this pure projection; staff is not ownership."""
        draft = canvas.status == "draft"
        return CanvasCapabilities(
            read_document=True,
            edit_metadata=draft and can_write,
            edit_document=draft and can_write,
            trash=draft and board.status == "active",
            restore=canvas.status == "trashed"
            and can_write
            and not cls.trash_expired(canvas, at=at),
            publish=draft and can_write,
            unpublish=published and board.status == "active",
        )

    async def board(
        self,
        tx: CanvasAccessReader,
        user_id: int | None,
        board_id: UUID,
        *,
        write: bool,
        read_lock: bool = False,
    ) -> tuple[Board, BoardMember | None]:
        board = (
            await tx.board.locked_board(board_id)
            if write
            else await tx.board.read_board(board_id, locked=read_lock)
        )
        if board is None:
            raise CanvasException(CanvasErrorCode.NOT_FOUND)
        member = await tx.board.member(board.id, user_id) if user_id is not None else None
        try:
            self.permissions.check_read(board, member)
        except BoardException as error:
            if error.code == BoardErrorCode.NOT_FOUND:
                raise CanvasException(CanvasErrorCode.NOT_FOUND) from None
            raise
        return board, member

    @staticmethod
    async def active_account(tx: CanvasAccessReader, user_id: int) -> None:
        # Lock before Canvas rows, matching account deletion's User -> Canvas FK update.
        if not await tx.board.lock_active_user(user_id):
            raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)

    async def context(
        self, tx: CanvasAccessReader, user_id: int, canvas_id: UUID, *, write: bool = False
    ) -> tuple[Board, BoardMember, Canvas]:
        board_id = await tx.board_id(canvas_id)
        if board_id is None:
            raise CanvasException(CanvasErrorCode.NOT_FOUND)
        board, member = await self.board(tx, user_id, board_id, write=write)
        if write:
            await self.active_account(tx, user_id)
        canvas = await tx.canvas(canvas_id, locked=write)
        if canvas is None:
            raise CanvasException(CanvasErrorCode.NOT_FOUND)
        member = _require_author(canvas, member, user_id)
        if write and board.status != "active":
            raise CanvasException(CanvasErrorCode.FORBIDDEN)
        return board, member, canvas

    async def read_context(
        self,
        tx: CanvasAccessReader,
        user_id: int | None,
        canvas_id: UUID,
        *,
        view: str | None = None,
        write: bool = False,
        metadata_only: bool = False,
    ) -> CanvasReadContext:
        """Coherent current policy plus an explicit owner draft or published snapshot."""
        board_id = await tx.board_id(canvas_id)
        if board_id is None:
            raise CanvasException(CanvasErrorCode.NOT_FOUND)
        board, member = await self.board(tx, user_id, board_id, write=write, read_lock=True)
        if user_id is not None:
            await self.active_account(tx, user_id)
        canvas = await tx.canvas(canvas_id, locked=write, shared=not write)
        if canvas is None:
            raise CanvasException(CanvasErrorCode.NOT_FOUND)
        own = user_id is not None and canvas.author_id == user_id
        if view == "draft" or (view is None and own):
            author = _require_author(canvas, member, user_id)
            return CanvasReadContext(board, author, canvas, None)
        publication = (
            await tx.publication(canvas.id, metadata_only=True)
            if metadata_only
            else await tx.publication(canvas.id)
        )
        snapshot = _require_publication(canvas, publication, member)
        actions = await self._actions(tx.board, board, member, canvas.shelf_id)
        if not actions["read_canvas"]:
            raise CanvasException(CanvasErrorCode.NOT_FOUND)
        return CanvasReadContext(board, member, canvas, snapshot, actions)

    async def _actions(
        self, reader: BoardAccessReader, board: Board, member: BoardMember | None, shelf_id: UUID
    ) -> dict[BoardAction, bool]:
        grades = {grade.id: grade for grade in await reader.grades(board.id)}
        policies, overrides = await reader.policy_rows(board.id)
        return self.permissions.shelf_capabilities(
            board, member, shelf_id, grades, policies, overrides
        )

    async def can_write(
        self, tx: CanvasAccessReader, board: Board, member: BoardMember, shelf_id: UUID
    ) -> bool:
        actions = await self._actions(tx.board, board, member, shelf_id)
        return actions["create_canvas"]

    async def require_write(
        self, tx: CanvasAccessReader, board: Board, member: BoardMember, shelf_id: UUID
    ) -> None:
        if not await self.can_write(tx, board, member, shelf_id):
            raise CanvasException(CanvasErrorCode.FORBIDDEN)

    @staticmethod
    async def shelf(tx: CanvasAccessReader, board_id: UUID, shelf_id: UUID) -> Shelf:
        shelf = await tx.shelf(board_id, shelf_id)
        if shelf is None or shelf.classification != "manual":
            raise CanvasException(CanvasErrorCode.INVALID_SHELF)
        return shelf
