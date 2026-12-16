"""Subscriptions select feeds without conferring membership or permissions."""

from uuid import UUID

from app.common.community.board import BoardSubscriptionResponse
from app.common.community.errors import AuthErrorCode, AuthException, BoardErrorCode, BoardException
from app.modules.community.board.interface import BoardSubscriptionModule
from app.modules.community.common.infrastructure.board import BoardStore
from app.modules.community.common.infrastructure.board_permission import BoardPermissions
from app.modules.community.common.repository import BoardRepository


class BoardSubscriptionModuleImpl(BoardSubscriptionModule):
    def __init__(
        self,
        permissions: BoardPermissions,
        repository: BoardRepository,
    ):
        self.permissions = permissions
        self.repository: BoardStore = repository

    async def _context(self, tx, user_id, board_id, *, write):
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

    async def get(self, user_id: int, board_id: UUID) -> BoardSubscriptionResponse:
        async with self.repository.transaction(write=False) as tx:
            await self._context(tx, user_id, board_id, write=False)
            return BoardSubscriptionResponse(subscribed=await tx.subscribed(board_id, user_id))

    async def set(
        self, user_id: int, board_id: UUID, *, subscribed: bool
    ) -> BoardSubscriptionResponse:
        async with self.repository.transaction() as tx:
            board = await self._context(tx, user_id, board_id, write=True)
            if subscribed and board.status != "active":
                raise BoardException(BoardErrorCode.FORBIDDEN)
            await tx.set_subscription(board_id, user_id, subscribed=subscribed)
            return BoardSubscriptionResponse(subscribed=subscribed)
