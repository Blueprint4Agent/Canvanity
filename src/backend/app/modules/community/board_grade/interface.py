from typing import Protocol
from uuid import UUID

from app.common.domain.community.board import (
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardGradeResponse,
    BoardGradesResponse,
)


class BoardGradeModule(Protocol):
    async def list(self, user_id: int | None, board_id: UUID) -> BoardGradesResponse: ...
    async def create(
        self, user_id: int, board_id: UUID, form: BoardGradeCreateForm
    ) -> BoardGradeResponse: ...
    async def change(
        self, user_id: int, board_id: UUID, grade_id: UUID, form: BoardGradePatchForm
    ) -> BoardGradeResponse: ...
    async def reorder(
        self, user_id: int, board_id: UUID, form: BoardGradeOrderForm
    ) -> BoardGradesResponse: ...
    async def delete(
        self, user_id: int, board_id: UUID, grade_id: UUID, form: BoardGradeDeleteForm
    ) -> BoardGradesResponse: ...
