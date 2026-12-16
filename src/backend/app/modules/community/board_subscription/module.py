"""Subscriptions select feeds without conferring membership or permissions."""

from uuid import UUID

from app.common.community_errors import AuthErrorCode, BoardErrorCode
from app.modules.community.board_subscription.interface import BoardSubscriptionResult
from app.modules.community.common.domain.board_permission import BoardPermissionPolicy
from app.modules.community.common.domain.entity import Board
from app.modules.community.common.exceptions import AuthException, BoardException
from app.modules.community.common.repository.board import BoardRepository, BoardTransaction

from .interface import BoardSubscriptionModule


class BoardSubscriptionModuleImpl(BoardSubscriptionModule):
    def __init__(
        self,
        permissions: BoardPermissionPolicy,
        repository: BoardRepository,
    ):
        self.permissions = permissions
        self.repository = repository

    async def _context(
        self, tx: BoardTransaction, user_id: int, board_id: UUID, *, write: bool
    ) -> Board:
        board = (
            await tx.locked_board(board_id) if write else await tx.read_board(board_id, locked=True)
        )
        if board is None:
            raise BoardException(BoardErrorCode.NOT_FOUND)
        member = await tx.member(board_id, user_id)
        self.permissions.check_read(board, member)
        if not await tx.lock_active_user(user_id):
            raise AuthException(AuthErrorCode.USER_NOT_FOUND)
        return board

    async def get(self, user_id: int, board_id: UUID) -> BoardSubscriptionResult:
        async with self.repository.transaction(write=False) as tx:
            await self._context(tx, user_id, board_id, write=False)
            return BoardSubscriptionResult(subscribed=await tx.subscribed(board_id, user_id))

    async def set(
        self, user_id: int, board_id: UUID, *, subscribed: bool
    ) -> BoardSubscriptionResult:
        async with self.repository.transaction() as tx:
            board = await self._context(tx, user_id, board_id, write=True)
            if subscribed and board.status != "active":
                raise BoardException(BoardErrorCode.FORBIDDEN)
            await tx.set_subscription(board_id, user_id, subscribed=subscribed)
            return BoardSubscriptionResult(subscribed=subscribed)
