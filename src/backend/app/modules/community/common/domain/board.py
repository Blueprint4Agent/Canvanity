from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_media import BoardMediaSummary
from app.common.domain.community.board_policy import ActionPolicy
from app.common.domain.community.canvas_feed import CanvasFeedItem
from app.modules.community.common.domain.entity import (
    Board,
    BoardMember,
    BoardMemberGrade,
    BoardPolicy,
    Shelf,
    ShelfPolicy,
)


@dataclass(frozen=True, slots=True)
class BoardLayoutData:
    revision: int
    document: BoardLayoutDocument


@dataclass(frozen=True, slots=True)
class BoardMemberData:
    member: BoardMember
    grade: BoardMemberGrade
    name: str
    handle: str | None


@dataclass(frozen=True, slots=True)
class BoardHomeData:
    board: Board
    member: BoardMember | None
    grades: list[BoardMemberGrade]
    policies: dict[str, BoardPolicy]
    overrides: dict[tuple[UUID, str], ShelfPolicy]
    shelves: list[Shelf]
    interests: list[str]
    layout: BoardLayoutData | None
    account_active: bool
    collections: dict[UUID | None, list[CanvasFeedItem]]
    media: dict[str, BoardMediaSummary]


@dataclass(frozen=True, slots=True)
class BoardGradeData:
    board: Board
    member: BoardMember | None
    grades: list[BoardMemberGrade]


def action_policy(row: BoardPolicy | ShelfPolicy) -> ActionPolicy:
    return ActionPolicy(
        audience=row.audience,
        min_grade_id=row.min_grade_id,
        staff_only=row.staff_only,
        staff_bypass=row.staff_bypass,
    )
