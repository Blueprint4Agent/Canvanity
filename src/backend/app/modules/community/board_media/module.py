"""Current Board policy and private image I/O, outside persistence transactions."""

import asyncio
import hashlib
from collections.abc import AsyncIterable
from uuid import UUID, uuid4

from app.common.community_errors import AssetErrorCode, BoardErrorCode
from app.common.domain.community.board_policy import BoardMediaSlot
from app.common.logging import report_error
from app.modules.community.board_media.interface import BoardMediaChangeCommand
from app.modules.community.common.domain.asset_keys import valid_asset_key
from app.modules.community.common.domain.board_media import MAX_BOARD_REVISION
from app.modules.community.common.domain.board_permission import BoardPermissionPolicy
from app.modules.community.common.domain.entity import Board
from app.modules.community.common.domain.image import ImageEncoder, ImageStorage
from app.modules.community.common.exceptions import AssetException, BoardException
from app.modules.community.common.interface import BoardMediaUpdateResult
from app.modules.community.common.repository.board_media import (
    BoardMediaRepository,
    BoardMediaTransaction,
)

from .interface import BoardMediaModule


class BoardMediaModuleImpl(BoardMediaModule):
    def __init__(
        self,
        permissions: BoardPermissionPolicy,
        repository: BoardMediaRepository,
        storage: ImageStorage,
        encoder: ImageEncoder,
    ):
        self.permissions = permissions
        self.repository = repository
        self.storage = storage
        self.encoder = encoder

    async def _write_context(
        self, tx: BoardMediaTransaction, user_id: int, board_id: UUID, expected_revision: int
    ) -> Board:
        board = await tx.board.locked_board(board_id)
        if board is None:
            raise BoardException(BoardErrorCode.NOT_FOUND)
        if not await tx.board.lock_active_user(user_id):
            raise BoardException(BoardErrorCode.NOT_FOUND)
        member = await tx.board.member(board.id, user_id)
        self.permissions.check_manage_structure(board, member, write=True)
        if board.revision != expected_revision:
            raise BoardException(BoardErrorCode.CONFLICT, {"current_revision": board.revision})
        return board

    async def _failed(self, asset_id: UUID) -> None:
        try:
            await self.repository.upload_failed(asset_id)
        except (AssetException, BoardException) as error:
            report_error(error, code="ASSET_CLEANUP_DEFERRED")

    async def upload(
        self,
        user_id: int,
        board_id: UUID,
        slot: BoardMediaSlot,
        form: BoardMediaChangeCommand,
        chunks: AsyncIterable[bytes],
    ) -> BoardMediaUpdateResult:
        # Permission and CAS precede reading/decoding the bounded multipart file.
        async with self.repository.transaction() as tx:
            board = await self._write_context(tx, user_id, board_id, form.expected_revision)
            if board.revision >= MAX_BOARD_REVISION:
                raise BoardException(BoardErrorCode.REVISION_EXHAUSTED)
        image = await self.encoder.encode(chunks)
        asset_id = uuid4()
        key = f"board-media/{asset_id}/{uuid4().hex}.webp"
        async with self.repository.transaction() as tx:
            board = await self._write_context(tx, user_id, board_id, form.expected_revision)
            await tx.reserve(
                board,
                user_id,
                id=asset_id,
                slot=slot,
                object_key=key,
                storage_fingerprint=self.storage.fingerprint,
                storage_location=self.storage.descriptor,
                byte_size=len(image.data),
                width=image.width,
                height=image.height,
                frame_count=image.frames,
                sha256=hashlib.sha256(image.data).hexdigest(),
            )
        try:
            await self.storage.put(key, image.data)
            async with self.repository.transaction() as tx:
                board = await self._write_context(tx, user_id, board_id, form.expected_revision)
                result = await tx.select(board, user_id, slot, asset_id, form.reason)
        except BaseException:
            await asyncio.shield(self._failed(asset_id))
            raise
        return result

    async def remove(
        self, user_id: int, board_id: UUID, slot: BoardMediaSlot, form: BoardMediaChangeCommand
    ) -> BoardMediaUpdateResult:
        async with self.repository.transaction() as tx:
            board = await self._write_context(tx, user_id, board_id, form.expected_revision)
            result = await tx.select(board, user_id, slot, None, form.reason)
        return result

    async def _read_context(
        self, user_id: int | None, board_id: UUID, slot: BoardMediaSlot, asset_id: UUID
    ) -> tuple[str, str, dict[str, str], int, str]:
        async with self.repository.transaction(write=False) as tx:
            board = await tx.board.read_board(board_id)
            if board is None or (user_id is not None and not await tx.account_active(user_id)):
                raise BoardException(BoardErrorCode.MEDIA_NOT_FOUND)
            member = await tx.board.member(board_id, user_id) if user_id is not None else None
            self.permissions.check_read(board, member)
            asset = await tx.current(board_id, slot, asset_id)
            if asset is None:
                raise BoardException(BoardErrorCode.MEDIA_NOT_FOUND)
            return (
                asset.object_key,
                asset.storage_fingerprint,
                asset.storage_location,
                asset.byte_size,
                asset.sha256,
            )

    async def read(
        self, user_id: int | None, board_id: UUID, slot: BoardMediaSlot, asset_id: UUID
    ) -> bytes:
        context = await self._read_context(user_id, board_id, slot, asset_id)
        key, fingerprint, location, size, digest = context
        if (
            fingerprint != self.storage.fingerprint
            or location != self.storage.descriptor
            or not valid_asset_key(key, asset_id, namespace="board-media")
        ):
            raise AssetException(AssetErrorCode.UNAVAILABLE)
        image = await self.storage.read(key, size=size, digest=digest)
        if image is None:
            raise BoardException(BoardErrorCode.MEDIA_NOT_FOUND)
        if await self._read_context(user_id, board_id, slot, asset_id) != context:
            raise BoardException(BoardErrorCode.MEDIA_NOT_FOUND)
        return image
