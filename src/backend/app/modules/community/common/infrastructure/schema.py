"""커뮤니티 테이블과 제약을 공통 메타데이터에 등록한다."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base
from app.modules.community.common.domain.asset import JOB_STATES

DocumentJSON = JSON().with_variant(JSONB(), "postgresql")


def utc_now() -> datetime:
    return datetime.now(UTC)


class Interest(Base):
    __tablename__ = "interests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name_ko: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(40), nullable=False)
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1000, server_default=text("1000"), nullable=False
    )
    aliases: Mapped[list["InterestAlias"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class InterestAlias(Base):
    __tablename__ = "interest_aliases"
    alias: Mapped[str] = mapped_column(String(80), primary_key=True)
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="CASCADE"), nullable=False
    )


class UserInterest(Base):
    __tablename__ = "user_interests"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    interest: Mapped[Interest] = relationship(lazy="joined")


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


class BoardMediaAsset(Base):
    __tablename__ = "board_media_assets"
    __table_args__ = (
        UniqueConstraint("storage_fingerprint", "object_key", name="uq_board_media_object"),
        UniqueConstraint("board_id", "slot", "id", "state", name="uq_board_media_ref_target"),
        CheckConstraint("slot IN ('avatar','cover')", name="ck_board_media_slot"),
        CheckConstraint("state IN ('pending','ready','deleting')", name="ck_board_media_state"),
        CheckConstraint(
            "byte_size > 0 AND width > 0 AND height > 0 AND frame_count > 0",
            name="ck_board_media_dimensions",
        ),
        CheckConstraint(
            "content_type = 'image/webp' AND byte_size <= 8388608 AND frame_count <= 100 AND CAST(width AS BIGINT) * height * frame_count <= 16000000",
            name="ck_board_media_bounds",
        ),
        Index("ix_board_media_owner", "owner_id"),
        Index("ix_board_media_board_state", "board_id", "state"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="RESTRICT"))
    slot: Mapped[str] = mapped_column(String(6))
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    object_key: Mapped[str] = mapped_column(String(512))
    storage_fingerprint: Mapped[str] = mapped_column(String(64))
    storage_location: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    content_type: Mapped[str] = mapped_column(
        String(50), default="image/webp", server_default="image/webp"
    )
    byte_size: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    frame_count: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending")
    upload_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BoardMediaRef(Base):
    __tablename__ = "board_media_refs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["board_id", "slot", "asset_id", "asset_state"],
            [
                "board_media_assets.board_id",
                "board_media_assets.slot",
                "board_media_assets.id",
                "board_media_assets.state",
            ],
            name="fk_board_media_ref",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        CheckConstraint("slot IN ('avatar','cover')", name="ck_board_media_ref_slot"),
        CheckConstraint("asset_state = 'ready'", name="ck_board_media_ref_ready"),
        Index("ix_board_media_refs_asset", "asset_id"),
    )
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("boards.id", ondelete="RESTRICT"), primary_key=True
    )
    slot: Mapped[str] = mapped_column(String(6), primary_key=True)
    asset_id: Mapped[UUID] = mapped_column(Uuid)
    asset_state: Mapped[str] = mapped_column(String(10), default="ready", server_default="ready")


class Canvas(Base):
    __tablename__ = "canvases"
    __table_args__ = (
        Index("uq_canvas_board_id", "board_id", "id", unique=True),
        ForeignKeyConstraint(
            ["board_id", "shelf_id"],
            ["shelves.board_id", "shelves.id"],
            ondelete="RESTRICT",
            name="fk_canvas_shelf",
        ),
        CheckConstraint("status IN ('draft','trashed')", name="ck_canvas_status"),
        CheckConstraint("visibility IN ('public','members')", name="ck_canvas_visibility"),
        CheckConstraint("revision >= 0", name="ck_canvas_revision"),
        CheckConstraint(
            "(status = 'draft' AND trashed_at IS NULL) OR (status = 'trashed' AND trashed_at IS NOT NULL)",
            name="ck_canvas_trash_state",
        ),
        Index("ix_canvases_board_shelf", "board_id", "shelf_id"),
        Index("ix_canvases_author_id", "author_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="RESTRICT"))
    shelf_id: Mapped[UUID] = mapped_column(Uuid)
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    status: Mapped[str] = mapped_column(String(12), default="draft", server_default="draft")
    visibility: Mapped[str] = mapped_column(String(10), default="members", server_default="members")
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    trashed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasDocument(Base):
    __tablename__ = "canvas_documents"
    __table_args__ = (CheckConstraint("revision >= 0", name="ck_canvas_document_revision"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    document: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasLike(Base):
    __tablename__ = "canvas_likes"
    __table_args__ = (Index("ix_canvas_likes_user", "user_id"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasPublicationCounter(Base):
    """Persistent state CAS token, including transitions to an unpublished state."""

    __tablename__ = "canvas_publication_counters"
    __table_args__ = (CheckConstraint("revision >= 0", name="ck_publication_counter_revision"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")


class CanvasPublication(Base):
    __tablename__ = "canvas_publications"
    __table_args__ = (
        CheckConstraint("publication_revision > 0", name="ck_publication_revision"),
        CheckConstraint(
            "source_metadata_revision >= 0 AND source_document_revision >= 0",
            name="ck_publication_source_revisions",
        ),
        CheckConstraint("visibility IN ('public','members')", name="ck_publication_visibility"),
        Index("ix_canvas_publications_published", "published_at", "canvas_id"),
    )
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    publication_revision: Mapped[int] = mapped_column(BigInteger)
    source_metadata_revision: Mapped[int] = mapped_column(BigInteger)
    source_document_revision: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500))
    visibility: Mapped[str] = mapped_column(String(10))
    document: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CanvasPublicationTag(Base):
    __tablename__ = "canvas_publication_tags"
    __table_args__ = (
        CheckConstraint("position >= 0 AND position < 10", name="ck_publication_tag_position"),
        UniqueConstraint("canvas_id", "position", name="uq_publication_tag_position"),
        Index("ix_publication_tags_tag", "tag_id", "canvas_id"),
    )
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvas_publications.canvas_id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        ForeignKey("tags.id", ondelete="RESTRICT"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(40))
    position: Mapped[int] = mapped_column(Integer)


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        CheckConstraint("length(name) BETWEEN 1 AND 40", name="ck_tag_name_length"),
        CheckConstraint(
            "length(normalized_name) BETWEEN 1 AND 80", name="ck_tag_normalized_name_length"
        ),
        Index("uq_tag_normalized_name", "normalized_name", unique=True),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(40))
    normalized_name: Mapped[str] = mapped_column(
        String(80).with_variant(String(80, collation="C"), "postgresql")
    )


class CanvasTag(Base):
    __tablename__ = "canvas_tags"
    __table_args__ = (Index("ix_canvas_tags_tag", "tag_id"),)
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        ForeignKey("tags.id", ondelete="RESTRICT"), primary_key=True
    )


class CanvasComment(Base):
    __tablename__ = "canvas_comments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('visible','hidden','deleted')", name="ck_canvas_comment_status"
        ),
        CheckConstraint("revision >= 0", name="ck_canvas_comment_revision"),
        CheckConstraint(
            "(status = 'deleted' AND body = '') OR (status <> 'deleted' AND length(body) BETWEEN 1 AND 5000)",
            name="ck_canvas_comment_body",
        ),
        Index("ix_canvas_comments_page", "canvas_id", "created_at", "id"),
        Index("ix_canvas_comments_author", "author_id"),
        Index("ix_canvas_comments_moderator", "moderated_by"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    canvas_id: Mapped[UUID] = mapped_column(ForeignKey("canvases.id", ondelete="CASCADE"))
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    body: Mapped[str] = mapped_column(String(5000))
    status: Mapped[str] = mapped_column(String(7), default="visible", server_default="visible")
    revision: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    moderated_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    moderation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasView(Base):
    __tablename__ = "canvas_views"
    __table_args__ = (
        Index("ix_canvas_views_window", "canvas_id", "viewed_on"),
        Index("ix_canvas_views_expiry", "viewed_on"),
        Index("ix_canvas_views_user", "user_id"),
    )
    canvas_id: Mapped[UUID] = mapped_column(
        ForeignKey("canvases.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    viewed_on: Mapped[date] = mapped_column(Date, primary_key=True)


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["board_id", "canvas_id"],
            ["canvases.board_id", "canvases.id"],
            name="fk_asset_canvas",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("storage_fingerprint", "object_key", name="uq_asset_object"),
        UniqueConstraint("board_id", "canvas_id", "id", "state", name="uq_asset_ref_target"),
        CheckConstraint("state IN ('pending','ready','deleting')", name="ck_asset_state"),
        CheckConstraint(
            "byte_size > 0 AND width > 0 AND height > 0 AND frame_count > 0",
            name="ck_asset_dimensions",
        ),
        CheckConstraint(
            "content_type = 'image/webp' AND byte_size <= 8388608 AND frame_count <= 100 AND CAST(width AS BIGINT) * height * frame_count <= 16000000",
            name="ck_asset_bounds",
        ),
        Index("ix_assets_canvas", "board_id", "canvas_id", "state"),
        Index("ix_assets_owner", "owner_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    board_id: Mapped[UUID] = mapped_column(ForeignKey("boards.id", ondelete="RESTRICT"))
    canvas_id: Mapped[UUID] = mapped_column(Uuid)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    object_key: Mapped[str] = mapped_column(String(512))
    storage_fingerprint: Mapped[str] = mapped_column(String(64))
    storage_location: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    content_type: Mapped[str] = mapped_column(
        String(50), default="image/webp", server_default="image/webp"
    )
    byte_size: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    frame_count: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending")
    upload_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CanvasAssetRef(Base):
    __tablename__ = "canvas_asset_refs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["board_id", "canvas_id", "asset_id", "asset_state"],
            ["assets.board_id", "assets.canvas_id", "assets.id", "assets.state"],
            name="fk_canvas_asset_ref",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        CheckConstraint("scope IN ('draft','publication')", name="ck_asset_ref_scope"),
        CheckConstraint("asset_state = 'ready'", name="ck_asset_ref_ready"),
        Index("ix_asset_refs_asset", "asset_id"),
    )
    canvas_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    asset_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    scope: Mapped[str] = mapped_column(String(12), primary_key=True)
    board_id: Mapped[UUID] = mapped_column(Uuid)
    asset_state: Mapped[str] = mapped_column(String(10), default="ready", server_default="ready")


class AssetDeletionOutbox(Base):
    __tablename__ = "asset_deletion_outbox"
    __table_args__ = (
        UniqueConstraint("storage_fingerprint", "object_key", name="uq_asset_cleanup_object"),
        CheckConstraint(f"state IN ({JOB_STATES})", name="ck_asset_cleanup_state"),
        CheckConstraint("attempts >= 0", name="ck_asset_cleanup_attempts"),
        Index("ix_asset_cleanup_due", "state", "available_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    # Deliberately no parent FK: cleanup must outlive Board/Canvas/Asset deletion.
    asset_id: Mapped[UUID] = mapped_column(Uuid)
    board_id: Mapped[UUID] = mapped_column(Uuid)
    object_key: Mapped[str] = mapped_column(String(512))
    storage_fingerprint: Mapped[str] = mapped_column(String(64))
    storage_location: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    reason: Mapped[str] = mapped_column(String(24))
    state: Mapped[str] = mapped_column(String(12), default="pending", server_default="pending")
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    lease_token: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
