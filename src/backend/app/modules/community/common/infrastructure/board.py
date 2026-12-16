import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    and_,
    delete,
    exists,
    func,
    or_,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.common.community.board import (
    ACTIONS,
    BOARD_SETTING_FIELDS,
    MAX_BOARD_GRADES,
    SHELF_FIELDS,
    ActionPolicy,
    BoardAuditQuery,
    BoardCreateForm,
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardOwnershipMemberState,
    BoardOwnershipState,
    BoardPoliciesForm,
    BoardSettingsPatchForm,
    BoardSettingsState,
    PolicyAuditChange,
    ShelfAuditChange,
    ShelfCreateForm,
    ShelfOrderForm,
    ShelfPatchForm,
    ShelfPoliciesForm,
    ShelfPolicyActions,
    ShelfState,
    utc_now,
)
from app.common.community.board_layout import (
    BoardLayoutDocument,
    BoardLayoutSaveForm,
)
from app.common.community.board_layout_limits import MAX_BOARD_LAYOUT_REVISION
from app.common.community.board_media import BoardMediaSummary
from app.common.community.errors import BoardErrorCode, BoardException
from app.infrastructure.database.base import Base
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.infrastructure.interest import Interest
from app.modules.community.common.infrastructure.users import users
from app.modules.community.common.repository import BoardRepository as BoardRepositoryPort

if TYPE_CHECKING:
    from app.common.community.canvas_feed import CanvasFeedItem


DocumentJSON = JSON().with_variant(JSONB(), "postgresql")


class Board(Base):
    __tablename__ = "boards"
    __table_args__ = (
        CheckConstraint("visibility IN ('public','private')", name="ck_boards_visibility"),
        CheckConstraint("join_policy IN ('open','invite')", name="ck_boards_join_policy"),
        CheckConstraint(
            "visibility != 'private' OR join_policy = 'invite'", name="ck_boards_private_join"
        ),
        CheckConstraint("status IN ('active','suspended','archived')", name="ck_boards_status"),
        CheckConstraint("revision >= 0", name="ck_boards_revision"),
        Index("ix_boards_created_id", "created_at", "id"),
        Index("ix_boards_owner", "owner_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    rules: Mapped[str] = mapped_column(Text, default="", server_default="")
    visibility: Mapped[str] = mapped_column(String(10))
    join_policy: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default="active", server_default="active")
    revision: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BoardMemberGrade(Base):
    __tablename__ = "board_member_grades"
    __table_args__ = (
        UniqueConstraint("board_id", "id", name="uq_board_grade_board_id"),
        UniqueConstraint("board_id", "name", name="uq_board_grade_name"),
        UniqueConstraint("board_id", "rank", name="uq_board_grade_rank"),
        CheckConstraint("rank >= 0", name="ck_board_grade_rank"),
        Index(
            "uq_board_grade_default",
            "board_id",
            unique=True,
            sqlite_where=text("is_default = 1"),
            postgresql_where=text("is_default"),
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(30))
    rank: Mapped[int] = mapped_column(Integer)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))


class BoardMember(Base):
    __tablename__ = "board_members"
    __table_args__ = (
        ForeignKeyConstraint(
            ["board_id", "grade_id"],
            ["board_member_grades.board_id", "board_member_grades.id"],
            name="fk_board_member_grade",
        ),
        CheckConstraint(
            "role IN ('owner','admin','moderator','member')", name="ck_board_member_role"
        ),
        CheckConstraint(
            "status IN ('active','pending','suspended','banned')", name="ck_board_member_status"
        ),
        Index("ix_board_members_page", "board_id", "joined_at", "user_id"),
        Index(
            "uq_board_member_owner",
            "board_id",
            unique=True,
            sqlite_where=text("role = 'owner'"),
            postgresql_where=text("role = 'owner'"),
        ),
    )
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    grade_id: Mapped[UUID] = mapped_column(Uuid)
    role: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(12))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BoardSubscription(Base):
    __tablename__ = "board_subscriptions"
    __table_args__ = (Index("ix_board_subscriptions_user", "user_id", "board_id"),)
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BoardInterest(Base):
    __tablename__ = "board_interests"
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True
    )
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="RESTRICT"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer)


class BoardPolicy(Base):
    __tablename__ = "board_policies"
    __table_args__ = (
        ForeignKeyConstraint(
            ["board_id", "min_grade_id"],
            ["board_member_grades.board_id", "board_member_grades.id"],
            name="fk_board_policy_grade",
        ),
        CheckConstraint(
            "action IN ('read_canvas','create_canvas','create_comment','react')",
            name="ck_board_policy_action",
        ),
        CheckConstraint("audience IN ('public','members')", name="ck_board_policy_audience"),
        CheckConstraint(
            "(audience = 'public' AND action = 'read_canvas' AND min_grade_id IS NULL AND NOT staff_only) OR (audience = 'members' AND ((staff_only AND min_grade_id IS NULL) OR (NOT staff_only AND min_grade_id IS NOT NULL)))",
            name="ck_board_policy_shape",
        ),
    )
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True
    )
    action: Mapped[str] = mapped_column(String(20), primary_key=True)
    audience: Mapped[str] = mapped_column(String(10))
    min_grade_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    staff_only: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    staff_bypass: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class Shelf(Base):
    __tablename__ = "shelves"
    __table_args__ = (
        UniqueConstraint("board_id", "id", name="uq_shelf_board_id"),
        UniqueConstraint("board_id", "slug", name="uq_shelf_slug"),
        CheckConstraint("purpose IN ('general','notice')", name="ck_shelf_purpose"),
        CheckConstraint("classification = 'manual'", name="ck_shelf_classification"),
        CheckConstraint("sort_order >= 0", name="ck_shelf_sort_order"),
        Index(
            "uq_shelf_default",
            "board_id",
            unique=True,
            sqlite_where=text("is_default = 1"),
            postgresql_where=text("is_default"),
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80))
    slug: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(2000), default="", server_default="")
    icon: Mapped[str] = mapped_column(
        String(40), default="messages-square", server_default="messages-square"
    )
    sort_order: Mapped[int] = mapped_column(Integer)
    purpose: Mapped[str] = mapped_column(String(10))
    classification: Mapped[str] = mapped_column(
        String(10), default="manual", server_default="manual"
    )
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ShelfPolicy(Base):
    __tablename__ = "shelf_policies"
    __table_args__ = (
        ForeignKeyConstraint(
            ["board_id", "shelf_id"],
            ["shelves.board_id", "shelves.id"],
            ondelete="CASCADE",
            name="fk_shelf_policy_shelf",
        ),
        ForeignKeyConstraint(
            ["board_id", "min_grade_id"],
            ["board_member_grades.board_id", "board_member_grades.id"],
            name="fk_shelf_policy_grade",
        ),
        CheckConstraint(
            "action IN ('read_canvas','create_canvas','create_comment','react')",
            name="ck_shelf_policy_action",
        ),
        CheckConstraint("audience IN ('public','members')", name="ck_shelf_policy_audience"),
        CheckConstraint(
            "(audience = 'public' AND action = 'read_canvas' AND min_grade_id IS NULL AND NOT staff_only) OR (audience = 'members' AND ((staff_only AND min_grade_id IS NULL) OR (NOT staff_only AND min_grade_id IS NOT NULL)))",
            name="ck_shelf_policy_shape",
        ),
    )
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True
    )
    shelf_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    action: Mapped[str] = mapped_column(String(20), primary_key=True)
    audience: Mapped[str] = mapped_column(String(10))
    min_grade_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    staff_only: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    staff_bypass: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class BoardLayout(Base):
    __tablename__ = "board_layouts"
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True
    )
    document: Mapped[dict] = mapped_column(DocumentJSON)
    revision: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class BoardMemberAudit(Base):
    __tablename__ = "board_member_audit"
    __table_args__ = (Index("ix_board_member_audit_page", "board_id", "created_at", "id"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="CASCADE"))
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(40))
    changes: Mapped[dict] = mapped_column(DocumentJSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


@dataclass
class BoardMemberData:
    member: BoardMember
    grade: BoardMemberGrade
    name: str
    handle: str | None


@dataclass
class BoardHomeData:
    board: Board
    member: BoardMember | None
    grades: list[BoardMemberGrade]
    policies: dict[str, BoardPolicy]
    overrides: dict[tuple[UUID, str], ShelfPolicy]
    shelves: list[Shelf]
    interests: list[str]
    layout: BoardLayout | None
    account_active: bool
    collections: dict[UUID | None, list["CanvasFeedItem"]]
    media: dict[str, BoardMediaSummary]


@dataclass
class BoardGradeData:
    board: Board
    member: BoardMember | None
    grades: list[BoardMemberGrade]


class BoardTransaction:
    """Session remains private; callers use domain persistence operations."""

    def __init__(self, db: AsyncSession):
        self._db = db

    async def media_batch(self, board_ids: list[UUID]) -> dict[UUID, dict[str, BoardMediaSummary]]:
        from app.modules.community.common.infrastructure.board_media import BoardMediaTransaction

        return await BoardMediaTransaction(self._db).current_batch(board_ids)

    async def lock_creator(self, user_id: int) -> bool:
        return (
            await self._db.scalar(
                select(users.c.id)
                .where(users.c.id == user_id, users.c.is_active.is_(True))
                .with_for_update()
            )
            is not None
        )

    async def owned_count(self, user_id: int) -> int:
        return await self._db.scalar(
            select(func.count()).select_from(Board).where(Board.owner_id == user_id)
        )

    async def slug_exists(self, slug: str) -> bool:
        return await self._db.scalar(select(Board.id).where(Board.slug == slug)) is not None

    async def active_interests(self, slugs: list[str]) -> dict[str, Interest]:
        rows = (
            await self._db.scalars(
                select(Interest).where(Interest.slug.in_(slugs), Interest.active.is_(True))
            )
        ).all()
        return {row.slug: row for row in rows}

    async def interest_slugs(self, board_id: UUID, *, active_only: bool = False) -> list[str]:
        statement = (
            select(Interest.slug)
            .join(BoardInterest, BoardInterest.interest_id == Interest.id)
            .where(BoardInterest.board_id == board_id)
        )
        if active_only:
            statement = statement.where(Interest.active.is_(True))
        return list((await self._db.scalars(statement.order_by(BoardInterest.position))).all())

    @staticmethod
    def _settings_state(board: Board, interest_ids: list[str]) -> dict:
        return BoardSettingsState(
            **{
                field: getattr(board, field)
                for field in BOARD_SETTING_FIELDS
                if field != "interest_ids"
            },
            interest_ids=interest_ids,
        ).model_dump(mode="json")

    async def update_settings(
        self,
        board: Board,
        actor_user_id: int,
        form: BoardSettingsPatchForm,
        interests: list[Interest] | None,
    ) -> list[str]:
        previous_ids = await self.interest_slugs(board.id)
        before = self._settings_state(board, previous_ids)
        for field in BOARD_SETTING_FIELDS:
            if field != "interest_ids" and field in form.model_fields_set:
                setattr(board, field, getattr(form, field))
        current_ids = previous_ids
        if interests is not None:
            current_ids = [interest.slug for interest in interests]
            if previous_ids != current_ids:
                await self._db.execute(
                    delete(BoardInterest).where(BoardInterest.board_id == board.id)
                )
                self._db.add_all(
                    [
                        BoardInterest(board_id=board.id, interest_id=interest.id, position=position)
                        for position, interest in enumerate(interests)
                    ]
                )
        after = self._settings_state(board, current_ids)
        if before != after:
            self._db.add(
                BoardMemberAudit(
                    board_id=board.id,
                    actor_user_id=actor_user_id,
                    target_user_id=None,
                    action="board_updated",
                    changes={"before": before, "after": after, "reason": form.reason},
                )
            )
            self._touch(board)
            await self._db.flush()
        return await self.interest_slugs(board.id, active_only=True)

    async def create_board(self, user_id: int, form: BoardCreateForm) -> Board:
        board = Board(
            owner_id=user_id,
            name=form.name,
            slug=form.slug,
            description=form.description,
            visibility=form.visibility,
            join_policy=form.join_policy,
        )
        self._db.add(board)
        await self._db.flush()
        return board

    async def locked_board(self, board_id: UUID) -> Board | None:
        return await self._db.scalar(select(Board).where(Board.id == board_id).with_for_update())

    async def layout(self, board_id: UUID) -> BoardLayout | None:
        return await self._db.scalar(
            select(BoardLayout).where(BoardLayout.board_id == board_id).with_for_update()
        )

    async def layout_source_shelves(self, board_id: UUID) -> set[UUID]:
        return set(
            (await self._db.scalars(select(Shelf.id).where(Shelf.board_id == board_id))).all()
        )

    async def save_layout(
        self, layout: BoardLayout, actor_user_id: int, form: BoardLayoutSaveForm
    ) -> None:
        if layout.revision != form.expected_revision:
            raise BoardException(
                BoardErrorCode.LAYOUT_CONFLICT, {"current_revision": layout.revision}
            )
        try:
            previous = BoardLayoutDocument.model_validate(layout.document).canonical_bytes()
        except ValidationError as error:
            raise BoardException(BoardErrorCode.UNAVAILABLE) from error
        desired = form.document.canonical_bytes()
        if previous == desired:
            return
        if layout.revision >= MAX_BOARD_LAYOUT_REVISION:
            raise BoardException(BoardErrorCode.LAYOUT_REVISION_EXHAUSTED)
        before_revision = layout.revision
        layout.document = form.document.model_dump(mode="json", exclude_none=True)
        layout.revision += 1
        self._db.add(
            BoardMemberAudit(
                board_id=layout.board_id,
                actor_user_id=actor_user_id,
                target_user_id=None,
                action="layout_updated",
                changes={
                    "before_revision": before_revision,
                    "after_revision": layout.revision,
                    "before_hash": hashlib.sha256(previous).hexdigest(),
                    "after_hash": hashlib.sha256(desired).hexdigest(),
                    "widget_count": len(form.document.widgets),
                    "reason": form.reason,
                },
            )
        )
        await self._db.flush()

    async def member(self, board_id: UUID, user_id: int) -> BoardMember | None:
        return await self._db.get(BoardMember, (board_id, user_id))

    async def subscribed(self, board_id: UUID, user_id: int) -> bool:
        return await self._db.get(BoardSubscription, (board_id, user_id)) is not None

    async def set_subscription(self, board_id: UUID, user_id: int, *, subscribed: bool) -> None:
        row = await self._db.get(BoardSubscription, (board_id, user_id))
        if subscribed and row is None:
            self._db.add(BoardSubscription(board_id=board_id, user_id=user_id))
        elif not subscribed and row is not None:
            await self._db.delete(row)
        await self._db.flush()

    async def grade(self, grade_id: UUID) -> BoardMemberGrade | None:
        return await self._db.get(BoardMemberGrade, grade_id)

    async def default_grade(self, board_id: UUID) -> BoardMemberGrade | None:
        return await self._db.scalar(
            select(BoardMemberGrade).where(
                BoardMemberGrade.board_id == board_id, BoardMemberGrade.is_default.is_(True)
            )
        )

    async def grades(self, board_id: UUID) -> list[BoardMemberGrade]:
        return list(
            (
                await self._db.scalars(
                    select(BoardMemberGrade)
                    .where(BoardMemberGrade.board_id == board_id)
                    .order_by(BoardMemberGrade.rank, BoardMemberGrade.id)
                )
            ).all()
        )

    async def grade_listing(self, board_id: UUID, user_id: int | None) -> BoardGradeData | None:
        # One statement keeps the list, access context and revision in the same snapshot.
        rows = (
            await self._db.execute(
                select(Board, BoardMember, BoardMemberGrade)
                .outerjoin(
                    BoardMember,
                    and_(BoardMember.board_id == Board.id, BoardMember.user_id == user_id),
                )
                .outerjoin(BoardMemberGrade, BoardMemberGrade.board_id == Board.id)
                .where(Board.id == board_id)
                .order_by(BoardMemberGrade.rank, BoardMemberGrade.id)
            )
        ).all()
        if not rows:
            return None
        return BoardGradeData(
            rows[0][0], rows[0][1], [row[2] for row in rows if row[2] is not None]
        )

    @staticmethod
    def _grade_state(grades: list[BoardMemberGrade]) -> list[dict]:
        return [
            {"id": str(g.id), "name": g.name, "rank": g.rank, "is_default": g.is_default}
            for g in sorted(grades, key=lambda g: (g.rank, g.id))
        ]

    async def _record_grade_change(
        self,
        board: Board,
        actor_user_id: int,
        action: str,
        before: list[dict],
        grades: list[BoardMemberGrade],
        reason: str,
        **details,
    ) -> None:
        if not 1 <= len(grades) <= MAX_BOARD_GRADES or sum(g.is_default for g in grades) != 1:
            raise BoardException(BoardErrorCode.UNAVAILABLE)
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=actor_user_id,
                target_user_id=None,
                action=action,
                changes={
                    "before": before,
                    "after": self._grade_state(grades),
                    "reason": reason,
                    **details,
                },
            )
        )
        self._touch(board)
        await self._db.flush()

    async def create_grade(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        form: BoardGradeCreateForm,
    ) -> BoardMemberGrade:
        before = self._grade_state(grades)
        grade = BoardMemberGrade(
            board_id=board.id, name=form.name, rank=form.rank, is_default=False
        )
        self._db.add(grade)
        await self._db.flush()
        grades.append(grade)
        await self._record_grade_change(
            board, actor_user_id, "grade_created", before, grades, form.reason
        )
        return grade

    async def change_grade(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        grade: BoardMemberGrade,
        form: BoardGradePatchForm,
    ) -> BoardMemberGrade:
        before = self._grade_state(grades)
        if form.name is not None:
            grade.name = form.name
        if form.is_default and not grade.is_default:
            for current in grades:
                current.is_default = False
            # The partial unique index is immediate: clear before assigning the new default.
            await self._db.flush()
            grade.is_default = True
        if before != self._grade_state(grades):
            await self._record_grade_change(
                board, actor_user_id, "grade_updated", before, grades, form.reason
            )
        return grade

    async def reorder_grades(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        form: BoardGradeOrderForm,
    ) -> list[BoardMemberGrade]:
        by_id = {grade.id: grade for grade in grades}
        ordered = [by_id[grade_id] for grade_id in form.grade_ids]
        if all(grade.rank == index * 10 for index, grade in enumerate(ordered)):
            return ordered
        before = self._grade_state(grades)
        # Avoid old and final ranks; adding to max(rank) could overflow PostgreSQL INTEGER.
        used = {g.rank for g in grades} | {index * 10 for index in range(len(grades))}
        candidate = 1
        for grade in ordered:
            while candidate in used:
                candidate += 1
            grade.rank = candidate
            used.add(candidate)
        await self._db.flush()
        for index, grade in enumerate(ordered):
            grade.rank = index * 10
        await self._db.flush()
        await self._record_grade_change(
            board, actor_user_id, "grades_reordered", before, ordered, form.reason
        )
        return ordered

    async def delete_grade(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        grade: BoardMemberGrade,
        replacement: BoardMemberGrade,
        form: BoardGradeDeleteForm,
    ) -> list[BoardMemberGrade]:
        before = self._grade_state(grades)
        counts = {}
        for model, column, label in (
            (BoardMember, BoardMember.grade_id, "reassigned_members"),
            (BoardPolicy, BoardPolicy.min_grade_id, "reassigned_board_policies"),
            (ShelfPolicy, ShelfPolicy.min_grade_id, "reassigned_shelf_policies"),
        ):
            result = await self._db.execute(
                update(model)
                .where(model.board_id == board.id, column == grade.id)
                .values({column: replacement.id})
            )
            counts[label] = result.rowcount
        if grade.is_default:
            grade.is_default = False
            await self._db.flush()
            replacement.is_default = True
        await self._db.delete(grade)
        await self._db.flush()
        remaining = [g for g in grades if g.id != grade.id]
        await self._record_grade_change(
            board,
            actor_user_id,
            "grade_deleted",
            before,
            remaining,
            form.reason,
            replacement_grade_id=str(replacement.id),
            **counts,
        )
        return remaining

    async def member_count(self, board_id: UUID) -> int:
        return await self._db.scalar(
            select(func.count()).select_from(BoardMember).where(BoardMember.board_id == board_id)
        )

    async def canvas_count(self, board_id: UUID, shelf_id: UUID | None = None) -> int:
        from app.modules.community.common.infrastructure.canvas import Canvas

        statement = select(func.count()).select_from(Canvas).where(Canvas.board_id == board_id)
        if shelf_id is not None:
            statement = statement.where(Canvas.shelf_id == shelf_id)
        return await self._db.scalar(statement)

    async def shelf_board_id(self, shelf_id: UUID) -> UUID | None:
        return await self._db.scalar(select(Shelf.board_id).where(Shelf.id == shelf_id))

    async def shelves(self, board_id: UUID) -> list[Shelf]:
        return list(
            (
                await self._db.scalars(
                    select(Shelf)
                    .where(Shelf.board_id == board_id)
                    .order_by(Shelf.sort_order, Shelf.id)
                )
            ).all()
        )

    async def policy_rows(
        self, board_id: UUID
    ) -> tuple[dict[str, BoardPolicy], dict[tuple[UUID, str], ShelfPolicy]]:
        policies = {
            p.action: p
            for p in (
                await self._db.scalars(select(BoardPolicy).where(BoardPolicy.board_id == board_id))
            ).all()
        }
        overrides = {
            (p.shelf_id, p.action): p
            for p in (
                await self._db.scalars(select(ShelfPolicy).where(ShelfPolicy.board_id == board_id))
            ).all()
        }
        return policies, overrides

    async def _policy_rows_for(
        self, board_id: UUID, shelf_id: UUID | None
    ) -> dict[str, BoardPolicy | ShelfPolicy]:
        statement = (
            select(BoardPolicy).where(BoardPolicy.board_id == board_id)
            if shelf_id is None
            else select(ShelfPolicy).where(
                ShelfPolicy.board_id == board_id, ShelfPolicy.shelf_id == shelf_id
            )
        )
        return {p.action: p for p in (await self._db.scalars(statement)).all()}

    @staticmethod
    def _policy_state(rows: dict) -> dict:
        return {
            action: ActionPolicy.model_validate(rows[action]).model_dump(mode="json")
            if action in rows
            else None
            for action in ACTIONS
        }

    async def _record_shelf_change(
        self, board: Board, actor_id: int, action: str, reason: str, change: ShelfAuditChange
    ) -> None:
        self._touch(board)
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=actor_id,
                action=action,
                changes={**change.model_dump(mode="json"), "reason": reason},
            )
        )
        await self._db.flush()

    async def _notice_policies(self, board_id: UUID, shelf_id: UUID) -> None:
        rows = await self._policy_rows_for(board_id, shelf_id)
        for action in ("create_canvas", "create_comment"):
            row = rows.get(action)
            if row is None:
                row = ShelfPolicy(board_id=board_id, shelf_id=shelf_id, action=action)
                self._db.add(row)
            row.audience, row.min_grade_id, row.staff_only, row.staff_bypass = (
                "members",
                None,
                True,
                False,
            )
        await self._db.flush()

    async def create_shelf(
        self, board: Board, actor_id: int, shelves: list[Shelf], form: ShelfCreateForm
    ) -> Shelf:
        shelf = Shelf(
            board_id=board.id,
            sort_order=max((s.sort_order for s in shelves), default=-1) + 1,
            **{key: getattr(form, key) for key in SHELF_FIELDS},
        )
        self._db.add(shelf)
        await self._db.flush()
        if shelf.purpose == "notice":
            await self._notice_policies(board.id, shelf.id)
        after = self._policy_state(await self._policy_rows_for(board.id, shelf.id))
        await self._record_shelf_change(
            board,
            actor_id,
            "shelf_created",
            form.reason,
            ShelfAuditChange(
                before=[],
                after=[ShelfState.model_validate(shelf)],
                policies_after=ShelfPolicyActions.model_validate(after),
            ),
        )
        return shelf

    async def change_shelf(
        self, board: Board, actor_id: int, shelf: Shelf, form: ShelfPatchForm
    ) -> None:
        before = ShelfState.model_validate(shelf)
        policies_before = self._policy_state(await self._policy_rows_for(board.id, shelf.id))
        for key in form.model_fields_set.intersection(SHELF_FIELDS):
            setattr(shelf, key, getattr(form, key))
        if before.purpose != "notice" and shelf.purpose == "notice":
            await self._notice_policies(board.id, shelf.id)
        after = ShelfState.model_validate(shelf)
        policies_after = self._policy_state(await self._policy_rows_for(board.id, shelf.id))
        if before == after and policies_before == policies_after:
            return
        await self._record_shelf_change(
            board,
            actor_id,
            "shelf_updated",
            form.reason,
            ShelfAuditChange(
                before=[before],
                after=[after],
                policies_before=ShelfPolicyActions.model_validate(policies_before),
                policies_after=ShelfPolicyActions.model_validate(policies_after),
            ),
        )

    async def reorder_shelves(
        self, board: Board, actor_id: int, shelves: list[Shelf], form: ShelfOrderForm
    ) -> list[Shelf]:
        by_id = {s.id: s for s in shelves}
        ordered = [by_id[key] for key in form.shelf_ids]
        if [s.id for s in shelves] == form.shelf_ids:
            return ordered
        before = [ShelfState.model_validate(s) for s in shelves]
        for index, shelf in enumerate(ordered):
            shelf.sort_order = index
        await self._record_shelf_change(
            board,
            actor_id,
            "shelves_reordered",
            form.reason,
            ShelfAuditChange(before=before, after=[ShelfState.model_validate(s) for s in ordered]),
        )
        return ordered

    async def delete_shelf(self, board: Board, actor_id: int, shelf: Shelf, reason: str) -> None:
        before = ShelfState.model_validate(shelf)
        policies = self._policy_state(await self._policy_rows_for(board.id, shelf.id))
        await self._db.execute(
            delete(ShelfPolicy).where(
                ShelfPolicy.board_id == board.id, ShelfPolicy.shelf_id == shelf.id
            )
        )
        await self._db.delete(shelf)
        await self._record_shelf_change(
            board,
            actor_id,
            "shelf_deleted",
            reason,
            ShelfAuditChange(
                before=[before],
                after=[],
                policies_before=ShelfPolicyActions.model_validate(policies),
            ),
        )

    async def replace_policies(
        self,
        board: Board,
        actor_id: int,
        shelf_id: UUID | None,
        form: BoardPoliciesForm | ShelfPoliciesForm,
    ) -> None:
        rows = await self._policy_rows_for(board.id, shelf_id)
        before = self._policy_state(rows)
        after = form.actions.model_dump(mode="json")
        if before == after:
            return
        for action in ACTIONS:
            desired, row = getattr(form.actions, action), rows.get(action)
            if desired is None:
                if row is not None:
                    await self._db.delete(row)
            elif row is None:
                model, keys = (
                    (BoardPolicy, {}) if shelf_id is None else (ShelfPolicy, {"shelf_id": shelf_id})
                )
                self._db.add(
                    model(board_id=board.id, action=action, **keys, **desired.model_dump())
                )
            else:
                for key, value in desired.model_dump().items():
                    setattr(row, key, value)
        self._touch(board)
        change = PolicyAuditChange(
            shelf_id=shelf_id,
            before=ShelfPolicyActions.model_validate(before),
            after=ShelfPolicyActions.model_validate(after),
        )
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=actor_id,
                action="policies_updated",
                changes={**change.model_dump(mode="json"), "reason": form.reason},
            )
        )
        await self._db.flush()

    async def lock_active_user(self, user_id: int) -> bool:
        # A shared row lock keeps deactivation/deletion from changing this decision before commit.
        return (
            await self._db.scalar(
                select(users.c.id)
                .where(users.c.id == user_id, users.c.is_active.is_(True))
                .with_for_update(read=True)
            )
            is not None
        )

    def _new_member(self, board: Board, user_id: int, grade_id: UUID) -> BoardMember:
        member = BoardMember(
            board_id=board.id, user_id=user_id, grade_id=grade_id, role="member", status="active"
        )
        self._db.add(member)
        return member

    async def join_member(self, board: Board, user_id: int, grade_id: UUID) -> BoardMember:
        member = self._new_member(board, user_id, grade_id)
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=user_id,
                target_user_id=user_id,
                action="member_joined",
                changes={"role": "member", "status": "active", "grade_id": str(grade_id)},
            )
        )
        self._touch(board)
        return member

    async def invite_member(
        self, board: Board, actor_user_id: int, user_id: int, grade_id: UUID, reason: str
    ) -> BoardMemberData:
        member = self._new_member(board, user_id, grade_id)
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=actor_user_id,
                target_user_id=user_id,
                action="member_invited",
                changes={"before": None, "after": self._member_state(member), "reason": reason},
            )
        )
        self._touch(board)
        await self._db.flush()
        result = await self.member_details(board.id, user_id)
        if result is None:
            raise BoardException(BoardErrorCode.UNAVAILABLE)
        return result

    async def leave_member(self, board: Board, member: BoardMember) -> None:
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=member.user_id,
                target_user_id=member.user_id,
                action="member_left",
                changes={
                    "previous_role": member.role,
                    "previous_status": member.status,
                    "previous_grade_id": str(member.grade_id),
                },
            )
        )
        await self._db.delete(member)
        self._touch(board)

    @staticmethod
    def _touch(board: Board) -> None:
        board.revision += 1
        board.updated_at = utc_now()

    @staticmethod
    def _ownership_state(board: Board, members: list[BoardMember]) -> dict:
        return BoardOwnershipState(
            owner_id=board.owner_id,
            members=[
                BoardOwnershipMemberState(
                    user_id=m.user_id, role=m.role, status=m.status, grade_id=m.grade_id
                )
                for m in sorted(members, key=lambda m: m.user_id)
            ],
        ).model_dump(mode="json")

    async def transfer_ownership(
        self, board: Board, owner: BoardMember, target: BoardMember, reason: str
    ) -> None:
        before = self._ownership_state(board, [owner, target])
        owner.role = "admin"
        # Free the immediate partial unique owner index before assigning the successor.
        await self._db.flush()
        target.role = "owner"
        board.owner_id = target.user_id
        self._touch(board)
        self._db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=owner.user_id,
                target_user_id=target.user_id,
                action="ownership_transferred",
                changes={
                    "before": before,
                    "after": self._ownership_state(board, [owner, target]),
                    "reason": reason,
                },
            )
        )
        await self._db.flush()

    async def delete_board(self, board: Board) -> None:
        from app.modules.community.common.infrastructure.asset import AssetTransaction
        from app.modules.community.common.infrastructure.board_media import BoardMediaTransaction
        from app.modules.community.common.infrastructure.canvas import Canvas, CanvasDocument

        await BoardMediaTransaction(self._db).delete_board_media(board.id)
        await AssetTransaction(self._db).delete_board_assets(board.id)

        canvas_ids = select(Canvas.id).where(Canvas.board_id == board.id)
        await self._db.execute(
            delete(CanvasDocument).where(CanvasDocument.canvas_id.in_(canvas_ids))
        )
        await self._db.execute(delete(Canvas).where(Canvas.board_id == board.id))
        for model in (
            ShelfPolicy,
            BoardPolicy,
            BoardMemberAudit,
            BoardInterest,
            BoardLayout,
            BoardMember,
            Shelf,
            BoardMemberGrade,
        ):
            await self._db.execute(delete(model).where(model.board_id == board.id))
        await self._db.delete(board)

    async def read_board(self, board_id: UUID, *, locked: bool = False) -> Board | None:
        if locked:
            return await self._db.scalar(
                select(Board).where(Board.id == board_id).with_for_update(read=True)
            )
        return await self._db.get(Board, board_id)

    @staticmethod
    def _member_statement(board_id: UUID):
        return (
            select(BoardMember, BoardMemberGrade, users.c.name, users.c.handle)
            .join(
                BoardMemberGrade,
                and_(
                    BoardMemberGrade.id == BoardMember.grade_id,
                    BoardMemberGrade.board_id == BoardMember.board_id,
                ),
            )
            .join(users, users.c.id == BoardMember.user_id)
            .where(BoardMember.board_id == board_id)
        )

    async def member_details(self, board_id: UUID, user_id: int) -> BoardMemberData | None:
        row = (
            await self._db.execute(
                self._member_statement(board_id).where(BoardMember.user_id == user_id)
            )
        ).one_or_none()
        return BoardMemberData(*row) if row is not None else None

    async def list_members(
        self,
        board_id: UUID,
        query: BoardMembersQuery,
        *,
        moderation_only: bool,
        before: tuple[datetime, int] | None,
    ) -> list[BoardMemberData]:
        statement = self._member_statement(board_id)
        if moderation_only:
            statement = statement.where(
                BoardMember.role == "member", BoardMember.status == "active"
            )
        if query.role is not None:
            statement = statement.where(BoardMember.role == query.role)
        if query.status is not None:
            statement = statement.where(BoardMember.status == query.status)
        if query.q.strip():
            statement = statement.where(
                or_(
                    users.c.name.icontains(query.q.strip(), autoescape=True),
                    users.c.handle.icontains(query.q.strip(), autoescape=True),
                )
            )
        if before:
            timestamp, user_id = before
            statement = statement.where(
                or_(
                    BoardMember.joined_at < timestamp,
                    and_(BoardMember.joined_at == timestamp, BoardMember.user_id < user_id),
                )
            )
        statement = statement.order_by(
            BoardMember.joined_at.desc(), BoardMember.user_id.desc()
        ).limit(query.limit + 1)
        return [BoardMemberData(*row) for row in (await self._db.execute(statement)).all()]

    @staticmethod
    def _member_state(member: BoardMember) -> dict:
        return {"role": member.role, "status": member.status, "grade_id": str(member.grade_id)}

    async def update_member(
        self, board: Board, member: BoardMember, actor_user_id: int, form: BoardMemberPatchForm
    ) -> BoardMemberData:
        previous = self._member_state(member)
        for field in ("role", "status", "grade_id"):
            if field in form.model_fields_set:
                setattr(member, field, getattr(form, field))
        current = self._member_state(member)
        if previous != current:
            self._db.add(
                BoardMemberAudit(
                    board_id=board.id,
                    actor_user_id=actor_user_id,
                    target_user_id=member.user_id,
                    action="member_updated",
                    changes={"before": previous, "after": current, "reason": form.reason},
                )
            )
            self._touch(board)
            await self._db.flush()
        result = await self.member_details(board.id, member.user_id)
        if result is None:
            raise BoardException(BoardErrorCode.MEMBER_NOT_FOUND)
        return result

    async def list_member_audit(
        self, board_id: UUID, query: BoardAuditQuery, *, before: tuple[datetime, UUID] | None
    ) -> list[BoardMemberAudit]:
        statement = select(BoardMemberAudit).where(
            BoardMemberAudit.board_id == board_id,
            BoardMemberAudit.created_at >= query.since,
            BoardMemberAudit.created_at <= query.until,
        )
        if query.target_user_id is not None:
            statement = statement.where(BoardMemberAudit.target_user_id == query.target_user_id)
        if before:
            timestamp, audit_id = before
            statement = statement.where(
                or_(
                    BoardMemberAudit.created_at < timestamp,
                    and_(BoardMemberAudit.created_at == timestamp, BoardMemberAudit.id < audit_id),
                )
            )
        return list(
            (
                await self._db.scalars(
                    statement.order_by(
                        BoardMemberAudit.created_at.desc(), BoardMemberAudit.id.desc()
                    ).limit(query.limit + 1)
                )
            ).all()
        )

    async def initialize(self, board: Board, user_id: int, interest_ids: list[int]) -> None:
        db = self._db
        grades = [
            BoardMemberGrade(board_id=board.id, name=name, rank=rank, is_default=rank == 0)
            for name, rank in (("뉴커머", 0), ("피너", 10), ("큐레이터", 20))
        ]
        db.add_all(grades)
        await db.flush()
        db.add(
            BoardMember(
                board_id=board.id,
                user_id=user_id,
                role="owner",
                status="active",
                grade_id=grades[0].id,
            )
        )
        for action in ACTIONS:
            public_read = action == "read_canvas" and board.visibility == "public"
            db.add(
                BoardPolicy(
                    board_id=board.id,
                    action=action,
                    audience="public" if public_read else "members",
                    min_grade_id=None
                    if public_read
                    else grades[1 if action == "create_canvas" else 0].id,
                    staff_only=False,
                    staff_bypass=True,
                )
            )
        db.add_all(
            [
                BoardInterest(board_id=board.id, interest_id=interest, position=index)
                for index, interest in enumerate(interest_ids)
            ]
        )
        shelves = [
            Shelf(
                board_id=board.id,
                name="공지사항",
                slug="notice",
                purpose="notice",
                sort_order=0,
                icon="megaphone",
                is_default=False,
            ),
            Shelf(
                board_id=board.id,
                name="자유 이야기",
                slug="general",
                purpose="general",
                sort_order=1,
                is_default=True,
            ),
        ]
        db.add_all(shelves)
        await db.flush()
        for action in ("create_canvas", "create_comment"):
            db.add(
                ShelfPolicy(
                    board_id=board.id,
                    shelf_id=shelves[0].id,
                    action=action,
                    audience="members",
                    min_grade_id=None,
                    staff_only=True,
                    staff_bypass=False,
                )
            )
        db.add(
            BoardLayout(
                board_id=board.id,
                document={
                    "schema_version": 1,
                    "widgets": [
                        {
                            "id": "board-intro",
                            "type": "board_intro",
                            "position": {"x": 100, "y": 100},
                            "size": {"width": 600, "height": 240},
                        },
                        {
                            "id": "shelves",
                            "type": "shelf_navigation",
                            "position": {"x": 100, "y": 420},
                            "size": {"width": 600, "height": 300},
                        },
                        {
                            "id": "latest",
                            "type": "canvas_collection",
                            "source": {"board_id": str(board.id), "sort": "latest", "limit": 6},
                            "position": {"x": 850, "y": 100},
                            "size": {"width": 850, "height": 650},
                        },
                    ],
                },
            )
        )
        db.add(
            BoardMemberAudit(
                board_id=board.id,
                actor_user_id=user_id,
                target_user_id=user_id,
                action="board_created",
                changes={"role": "owner", "grade_id": str(grades[0].id)},
            )
        )
        await db.flush()


BoardStore = BoardRepositoryPort[BoardTransaction, Board, BoardHomeData]


class BoardRepository(BoardStore):
    def __init__(self, db: OpenSession):
        self._open = db

    @asynccontextmanager
    async def transaction(
        self,
        *,
        write: bool = True,
        create_slug: str | None = None,
        deleting: bool = False,
        snapshot: bool = False,
    ) -> AsyncIterator[BoardTransaction]:
        try:
            async with self._open() as db:
                if write and db.bind.dialect.name == "sqlite":
                    await db.execute(text("BEGIN IMMEDIATE"))
                elif snapshot:
                    # Begin before the first read, including on SQLite's legacy driver mode.
                    await db.execute(
                        text(
                            "BEGIN"
                            if db.bind.dialect.name == "sqlite"
                            else "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                        )
                    )
                yield BoardTransaction(db)
                if write:
                    await db.commit()
        except IntegrityError as error:
            if deleting:
                raise BoardException(BoardErrorCode.NOT_EMPTY) from error
            if create_slug is not None:
                async with self.transaction(write=False) as tx:
                    if await tx.slug_exists(create_slug):
                        raise BoardException(BoardErrorCode.SLUG_TAKEN) from error
            raise BoardException(BoardErrorCode.UNAVAILABLE) from error
        except SQLAlchemyError as error:
            raise BoardException(BoardErrorCode.UNAVAILABLE) from error

    async def list_visible(
        self,
        user_id: int | None,
        *,
        limit: int,
        q: str,
        interest_id: str | None,
        mine: bool,
        before: tuple[datetime, UUID] | None,
    ) -> tuple[list[Board], dict[UUID, list[str]], dict[UUID, dict[str, BoardMediaSummary]], bool]:
        clause = Board.visibility == "public"
        if user_id is not None:
            active_member = exists().where(
                BoardMember.board_id == Board.id,
                BoardMember.user_id == user_id,
                BoardMember.status == "active",
            )
            blocked_member = exists().where(
                BoardMember.board_id == Board.id,
                BoardMember.user_id == user_id,
                BoardMember.status.in_(["banned", "suspended"]),
            )
            clause = and_(or_(clause, active_member), ~blocked_member)
        query = select(Board).where(Board.status.in_(["active", "archived"]), clause)
        if mine:
            query = query.where(Board.owner_id == user_id)
        if q:
            query = query.where(Board.name.contains(q, autoescape=True))
        if interest_id:
            query = query.where(
                exists().where(
                    BoardInterest.board_id == Board.id,
                    BoardInterest.interest_id == Interest.id,
                    Interest.slug == interest_id,
                    Interest.active.is_(True),
                )
            )
        if before is not None:
            created, last_id = before
            query = query.where(
                or_(
                    Board.created_at < created,
                    and_(Board.created_at == created, Board.id < last_id),
                )
            )
        async with self.transaction(write=False, snapshot=True) as tx:
            db = tx._db
            account_active = (
                user_id is None
                or await db.scalar(
                    select(users.c.id).where(users.c.id == user_id, users.c.is_active.is_(True))
                )
                is not None
            )
            boards = list(
                (
                    await db.scalars(
                        query.order_by(Board.created_at.desc(), Board.id.desc()).limit(limit + 1)
                    )
                ).all()
            )
            selected = boards[:limit]
            interests = {board.id: [] for board in selected}
            for board_id, slug in (
                await db.execute(
                    select(BoardInterest.board_id, Interest.slug)
                    .join(Interest, Interest.id == BoardInterest.interest_id)
                    .where(BoardInterest.board_id.in_(interests), Interest.active.is_(True))
                    .order_by(BoardInterest.position)
                )
            ).all():
                interests[board_id].append(slug)
            return boards, interests, await tx.media_batch(list(interests)), account_active

    async def home_data(
        self, user_id: int | None, *, board_id: UUID | None = None, slug: str | None = None
    ) -> BoardHomeData | None:
        from app.modules.community.common.infrastructure.canvas_feed import CanvasFeedRepository

        async with self.transaction(write=False, snapshot=True) as tx:
            db = tx._db
            board = await db.scalar(
                select(Board).where(
                    Board.id == board_id if board_id is not None else Board.slug == slug
                )
            )
            if board is None:
                return None
            member = await tx.member(board.id, user_id) if user_id is not None else None
            grades = list(
                (
                    await db.scalars(
                        select(BoardMemberGrade)
                        .where(BoardMemberGrade.board_id == board.id)
                        .order_by(BoardMemberGrade.rank)
                    )
                ).all()
            )
            policies = {
                p.action: p
                for p in (
                    await db.scalars(select(BoardPolicy).where(BoardPolicy.board_id == board.id))
                ).all()
            }
            overrides = {
                (p.shelf_id, p.action): p
                for p in (
                    await db.scalars(select(ShelfPolicy).where(ShelfPolicy.board_id == board.id))
                ).all()
            }
            shelves = list(
                (
                    await db.scalars(
                        select(Shelf)
                        .where(Shelf.board_id == board.id)
                        .order_by(Shelf.sort_order, Shelf.id)
                    )
                ).all()
            )
            interests = list(
                (
                    await db.scalars(
                        select(Interest.slug)
                        .join(BoardInterest, BoardInterest.interest_id == Interest.id)
                        .where(BoardInterest.board_id == board.id, Interest.active.is_(True))
                        .order_by(BoardInterest.position)
                    )
                ).all()
            )
            layout = await db.get(BoardLayout, board.id)
            account_active = (
                user_id is None
                or await db.scalar(
                    select(users.c.id).where(users.c.id == user_id, users.c.is_active.is_(True))
                )
                is not None
            )
            sources: dict[UUID | None, int] = {}
            if layout is not None:
                try:
                    document = BoardLayoutDocument.model_validate(layout.document)
                except ValidationError as error:
                    raise BoardException(BoardErrorCode.UNAVAILABLE) from error
                for widget in document.widgets:
                    if widget.type == "canvas_collection":
                        if widget.source.board_id != board.id:
                            raise BoardException(BoardErrorCode.UNAVAILABLE)
                        key = widget.source.shelf_id
                        sources[key] = max(sources.get(key, 0), widget.source.limit)
            collections = (
                await CanvasFeedRepository(self._open).read_home(db, user_id, board.id, sources)
                if account_active and sources
                else {}
            )
            return BoardHomeData(
                board,
                member,
                grades,
                policies,
                overrides,
                shelves,
                interests,
                layout,
                account_active,
                collections,
                (await tx.media_batch([board.id]))[board.id],
            )
