from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.modules.community.common.interface import (
    BoardGradeCreateCommand,
    BoardGradeDeleteCommand,
    BoardGradeOrderCommand,
    BoardGradePatchCommand,
    GradeSummary,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradesResult:
    items: list[GradeSummary]
    board_revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardGradeResult:
    grade: GradeSummary
    board_revision: int


class BoardGradeModule(Protocol):
    async def list(self, user_id: int | None, board_id: UUID) -> BoardGradesResult: ...
    async def create(
        self, user_id: int, board_id: UUID, form: BoardGradeCreateCommand
    ) -> BoardGradeResult: ...
    async def change(
        self, user_id: int, board_id: UUID, grade_id: UUID, form: BoardGradePatchCommand
    ) -> BoardGradeResult: ...
    async def reorder(
        self, user_id: int, board_id: UUID, form: BoardGradeOrderCommand
    ) -> BoardGradesResult: ...
    async def delete(
        self, user_id: int, board_id: UUID, grade_id: UUID, form: BoardGradeDeleteCommand
    ) -> BoardGradesResult: ...
