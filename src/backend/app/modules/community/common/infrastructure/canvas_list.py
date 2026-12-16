from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, case, exists, func, or_, select, text, true
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import load_only

from app.common.community.canvas import CanvasPublicationInfo, as_utc
from app.common.community.canvas_list import (
    CanvasListQuery,
)
from app.common.community.errors import CanvasErrorCode, CanvasException
from app.common.community.tag import TagResponse
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.infrastructure.board import (
    Board,
    BoardMember,
    BoardMemberGrade,
    BoardPolicy,
    Shelf,
    ShelfPolicy,
)
from app.modules.community.common.infrastructure.canvas import (
    Canvas,
    CanvasDocument,
    CanvasPublication,
    CanvasPublicationCounter,
)
from app.modules.community.common.infrastructure.tag import CanvasTag, Tag
from app.modules.community.common.infrastructure.users import users
from app.modules.community.common.repository import CanvasListRepository as CanvasListRepositoryPort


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


class CanvasListRepository(CanvasListRepositoryPort[CanvasListData]):
    def __init__(self, db: OpenSession):
        self._open = db

    async def read(
        self, user_id: int, query: CanvasListQuery, before: tuple[datetime, UUID] | None
    ) -> CanvasListData:
        # Own-draft read deliberately ignores Shelf read grade, like read_context(view=draft).
        boards = (
            select(Board.id.label("board_id"))
            .join(BoardMember, BoardMember.board_id == Board.id)
            .where(
                Board.status.in_(("active", "archived")),
                BoardMember.user_id == user_id,
                BoardMember.status == "active",
                Board.id == query.board_id if query.board_id is not None else true(),
            )
            .cte("owner_boards")
        )
        scope = true()
        if query.shelf_id is not None:
            scope = (
                select(Shelf.id)
                .join(boards, boards.c.board_id == Shelf.board_id)
                .where(Shelf.id == query.shelf_id)
                .exists()
            )
        elif query.board_id is not None:
            scope = select(boards.c.board_id).exists()
        flags = select(exists().where(users.c.id == user_id, users.c.is_active.is_(True)), scope)
        modified = case(
            (CanvasDocument.updated_at > Canvas.updated_at, CanvasDocument.updated_at),
            else_=Canvas.updated_at,
        )
        statement = (
            select(
                Canvas,
                Board,
                BoardMember,
                CanvasDocument.revision.label("document_revision"),
                CanvasDocument.updated_at.label("document_updated_at"),
                modified.label("last_modified_at"),
                func.coalesce(CanvasPublicationCounter.revision, 0).label("state_revision"),
                CanvasPublication.publication_revision,
                CanvasPublication.source_metadata_revision,
                CanvasPublication.source_document_revision,
                CanvasPublication.published_at,
            )
            .join(boards, boards.c.board_id == Canvas.board_id)
            .join(Board, Board.id == Canvas.board_id)
            .join(
                BoardMember,
                and_(BoardMember.board_id == Board.id, BoardMember.user_id == user_id),
            )
            .outerjoin(CanvasDocument, CanvasDocument.canvas_id == Canvas.id)
            .outerjoin(CanvasPublication, CanvasPublication.canvas_id == Canvas.id)
            .outerjoin(CanvasPublicationCounter, CanvasPublicationCounter.canvas_id == Canvas.id)
            .options(load_only(Board.id, Board.status, Board.visibility))
            .where(Canvas.author_id == user_id)
        )
        if query.shelf_id is not None:
            statement = statement.where(Canvas.shelf_id == query.shelf_id)
        if query.status != "all":
            statement = statement.where(Canvas.status == query.status)
        if query.publication != "all":
            published = CanvasPublication.canvas_id.is_not(None)
            statement = statement.where(
                published if query.publication == "published" else ~published
            )
        if before is not None:
            timestamp, canvas_id = before
            statement = statement.where(
                or_(modified < timestamp, and_(modified == timestamp, Canvas.id < canvas_id))
            )
        statement = statement.order_by(modified.desc(), Canvas.id.desc()).limit(query.limit + 1)
        try:
            async with self._open() as db:
                await db.execute(
                    text(
                        "BEGIN"
                        if db.bind.dialect.name == "sqlite"
                        else "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                    )
                )
                account, readable = (await db.execute(flags)).one()
                data = CanvasListData(bool(account), bool(readable))
                if not account or not readable:
                    return data
                if query.shelf_id is not None:
                    # Scope existence alone must not disclose an unreadable, unowned Shelf.
                    # Own presence ignores page/status/publication filters, like draft read.
                    scope_row = (
                        await db.execute(
                            select(
                                Board,
                                BoardMember,
                                exists().where(
                                    Canvas.author_id == user_id,
                                    Canvas.shelf_id == query.shelf_id,
                                    Canvas.board_id == Board.id,
                                ),
                            )
                            .join(boards, boards.c.board_id == Board.id)
                            .join(
                                BoardMember,
                                and_(
                                    BoardMember.board_id == Board.id,
                                    BoardMember.user_id == user_id,
                                ),
                            )
                            .join(Shelf, Shelf.board_id == Board.id)
                            .where(Shelf.id == query.shelf_id)
                            .options(load_only(Board.id, Board.status, Board.visibility))
                        )
                    ).one()
                    data.scope = CanvasListScope(
                        scope_row.Board, scope_row.BoardMember, query.shelf_id, bool(scope_row[2])
                    )
                rows = (await db.execute(statement)).all()
                for row in rows:
                    if row.document_revision is None or row.document_updated_at is None:
                        raise CanvasException(CanvasErrorCode.UNAVAILABLE)
                    data.rows.append(
                        CanvasListRow(
                            row.Canvas,
                            row.Board,
                            row.BoardMember,
                            row.document_revision,
                            as_utc(row.document_updated_at),
                            as_utc(row.last_modified_at),
                            row.state_revision,
                            CanvasPublicationInfo(
                                publication_revision=row.publication_revision,
                                source_metadata_revision=row.source_metadata_revision,
                                source_document_revision=row.source_document_revision,
                                published_at=row.published_at,
                            )
                            if row.publication_revision is not None
                            else None,
                        )
                    )
                if not rows and data.scope is None:
                    return data
                board_ids = {row.canvas.board_id for row in data.rows}
                shelf_ids = {row.canvas.shelf_id for row in data.rows}
                if data.scope is not None:
                    board_ids.add(data.scope.board.id)
                    shelf_ids.add(data.scope.shelf_id)
                canvas_ids = [row.canvas.id for row in data.rows]
                data.grades = {
                    grade.id: grade
                    for grade in await db.scalars(
                        select(BoardMemberGrade).where(BoardMemberGrade.board_id.in_(board_ids))
                    )
                }
                for policy in await db.scalars(
                    select(BoardPolicy).where(BoardPolicy.board_id.in_(board_ids))
                ):
                    data.policies.setdefault(policy.board_id, {})[policy.action] = policy
                data.overrides = {
                    (policy.shelf_id, policy.action): policy
                    for policy in await db.scalars(
                        select(ShelfPolicy).where(
                            ShelfPolicy.board_id.in_(board_ids), ShelfPolicy.shelf_id.in_(shelf_ids)
                        )
                    )
                }
                if canvas_ids:
                    tags = await db.execute(
                        select(CanvasTag.canvas_id, Tag.id, Tag.name)
                        .join(Tag, Tag.id == CanvasTag.tag_id)
                        .where(CanvasTag.canvas_id.in_(canvas_ids))
                        .order_by(Tag.normalized_name, Tag.id)
                    )
                    for canvas_id, tag_id, name in tags:
                        data.tags.setdefault(canvas_id, []).append(
                            TagResponse(id=tag_id, name=name)
                        )
                return data
        except SQLAlchemyError as error:
            raise CanvasException(CanvasErrorCode.UNAVAILABLE) from error
