"""Official layout management uses the current Board role under aggregate locks."""

from uuid import UUID

from app.common.community_errors import AuthErrorCode, BoardErrorCode
from app.modules.community.board_layout.interface import BoardLayoutResult
from app.modules.community.common.domain.board_permission import BoardPermissionPolicy
from app.modules.community.common.exceptions import AuthException, BoardException
from app.modules.community.common.interface import BoardLayoutSaveCommand
from app.modules.community.common.repository.board import BoardRepository

from .interface import BoardLayoutModule


class BoardLayoutModuleImpl(BoardLayoutModule):
    def __init__(
        self,
        permissions: BoardPermissionPolicy,
        repository: BoardRepository,
    ):
        self.permissions = permissions
        self.repository = repository

    async def get(self, user_id: int, board_id: UUID) -> BoardLayoutResult:
        return await self._manage(user_id, board_id, None)

    async def save(
        self, user_id: int, board_id: UUID, form: BoardLayoutSaveCommand
    ) -> BoardLayoutResult:
        return await self._manage(user_id, board_id, form)

    async def _manage(
        self, user_id: int, board_id: UUID, form: BoardLayoutSaveCommand | None
    ) -> BoardLayoutResult:
        async with self.repository.transaction() as tx:
            board = await tx.locked_board(board_id)
            if board is None:
                raise BoardException(BoardErrorCode.NOT_FOUND)
            if not await tx.lock_active_user(user_id):
                raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
            actor = await tx.member(board_id, user_id)
            self.permissions.check_manage_structure(board, actor, write=form is not None)
            layout = await tx.layout(board_id)
            if layout is None:
                raise BoardException(BoardErrorCode.UNAVAILABLE)
            if form is not None:
                # Reject stale saves first, even when their document is unchanged or invalid in scope.
                if layout.revision != form.expected_revision:
                    raise BoardException(
                        BoardErrorCode.LAYOUT_CONFLICT, {"current_revision": layout.revision}
                    )
                shelves = await tx.layout_source_shelves(board_id)
                for widget in form.document.widgets:
                    if widget.type == "canvas_collection" and (
                        widget.source.board_id != board_id
                        or (
                            widget.source.shelf_id is not None
                            and widget.source.shelf_id not in shelves
                        )
                    ):
                        raise BoardException(BoardErrorCode.INVALID_LAYOUT_SOURCE)
                await tx.save_layout(layout, user_id, form)
            document = tx.layout_document(layout)
            result = BoardLayoutResult(
                board_id=board_id, document=document, layout_revision=layout.revision
            )
        return result
