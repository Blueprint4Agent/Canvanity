from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from app.common.domain.community.canvas import CanvasPublicationInfo
from app.common.domain.community.tag import TagResponse
from app.modules.community.common.domain.entity import (
    Board,
    BoardMember,
    BoardMemberGrade,
    BoardPolicy,
    Canvas,
    ShelfPolicy,
)


@dataclass(frozen=True)
class CanvasListRow:
    canvas: Canvas
    board: Board
    member: BoardMember
    document_revision: int
    document_updated_at: datetime
    last_modified_at: datetime
    publication_revision: int
    publication: CanvasPublicationInfo | None


@dataclass
class CanvasListScope:
    board: Board
    member: BoardMember
    shelf_id: UUID
    has_own: bool


@dataclass
class CanvasListData:
    account_active: bool
    scope_readable: bool
    scope: CanvasListScope | None = None
    rows: list[CanvasListRow] = field(default_factory=list)
    grades: dict[UUID, BoardMemberGrade] = field(default_factory=dict)
    policies: dict[UUID, dict[str, BoardPolicy]] = field(default_factory=dict)
    overrides: dict[tuple[UUID, str], ShelfPolicy] = field(default_factory=dict)
    tags: dict[UUID, list[TagResponse]] = field(default_factory=dict)
