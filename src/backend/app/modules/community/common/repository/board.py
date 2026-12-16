"""보드와 소속 리소스가 같은 잠금·스냅샷에서 공유하는 저장소 계약."""

from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.common.domain.community.board import (
    BoardAuditQuery,
    BoardCreateForm,
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardPoliciesForm,
    BoardSettingsPatchForm,
    ShelfCreateForm,
    ShelfOrderForm,
    ShelfPatchForm,
    ShelfPoliciesForm,
)
from app.common.domain.community.board_layout import BoardLayoutSaveForm
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.domain.community.board_media import BoardMediaSummary
from app.modules.community.common.domain.board import (
    BoardGradeData,
    BoardHomeData,
    BoardMemberData,
)
from app.modules.community.common.domain.entity import (
    Board,
    BoardLayout,
    BoardMember,
    BoardMemberAudit,
    BoardMemberGrade,
    BoardPolicy,
    Interest,
    Shelf,
    ShelfPolicy,
)


class BoardTransaction(Protocol):
    async def media_batch(
        self, board_ids: list[UUID]
    ) -> dict[UUID, dict[str, BoardMediaSummary]]: ...
    async def lock_creator(self, user_id: int) -> bool: ...
    async def owned_count(self, user_id: int) -> int: ...
    async def slug_exists(self, slug: str) -> bool: ...
    async def active_interests(self, slugs: list[str]) -> dict[str, Interest]: ...
    async def interest_slugs(self, board_id: UUID, *, active_only: bool = False) -> list[str]: ...
    async def update_settings(
        self,
        board: Board,
        actor_user_id: int,
        form: BoardSettingsPatchForm,
        interests: list[Interest] | None,
    ) -> list[str]: ...
    async def create_board(self, user_id: int, form: BoardCreateForm) -> Board: ...
    async def locked_board(self, board_id: UUID) -> Board | None: ...
    async def layout(self, board_id: UUID) -> BoardLayout | None: ...
    def layout_document(self, layout: BoardLayout) -> BoardLayoutDocument: ...
    async def layout_source_shelves(self, board_id: UUID) -> set[UUID]: ...
    async def save_layout(
        self, layout: BoardLayout, actor_user_id: int, form: BoardLayoutSaveForm
    ) -> None: ...
    async def member(self, board_id: UUID, user_id: int) -> BoardMember | None: ...
    async def subscribed(self, board_id: UUID, user_id: int) -> bool: ...
    async def set_subscription(self, board_id: UUID, user_id: int, *, subscribed: bool) -> None: ...
    async def grade(self, grade_id: UUID) -> BoardMemberGrade | None: ...
    async def default_grade(self, board_id: UUID) -> BoardMemberGrade | None: ...
    async def grades(self, board_id: UUID) -> list[BoardMemberGrade]: ...
    async def grade_listing(self, board_id: UUID, user_id: int | None) -> BoardGradeData | None: ...
    async def create_grade(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        form: BoardGradeCreateForm,
    ) -> BoardMemberGrade: ...
    async def change_grade(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        grade: BoardMemberGrade,
        form: BoardGradePatchForm,
    ) -> BoardMemberGrade: ...
    async def reorder_grades(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        form: BoardGradeOrderForm,
    ) -> list[BoardMemberGrade]: ...
    async def delete_grade(
        self,
        board: Board,
        actor_user_id: int,
        grades: list[BoardMemberGrade],
        grade: BoardMemberGrade,
        replacement: BoardMemberGrade,
        form: BoardGradeDeleteForm,
    ) -> list[BoardMemberGrade]: ...
    async def member_count(self, board_id: UUID) -> int: ...
    async def canvas_count(self, board_id: UUID, shelf_id: UUID | None = None) -> int: ...
    async def shelf_board_id(self, shelf_id: UUID) -> UUID | None: ...
    async def shelves(self, board_id: UUID) -> list[Shelf]: ...
    async def policy_rows(
        self, board_id: UUID
    ) -> tuple[dict[str, BoardPolicy], dict[tuple[UUID, str], ShelfPolicy]]: ...
    async def create_shelf(
        self, board: Board, actor_id: int, shelves: list[Shelf], form: ShelfCreateForm
    ) -> Shelf: ...
    async def change_shelf(
        self, board: Board, actor_id: int, shelf: Shelf, form: ShelfPatchForm
    ) -> None: ...
    async def reorder_shelves(
        self, board: Board, actor_id: int, shelves: list[Shelf], form: ShelfOrderForm
    ) -> list[Shelf]: ...
    async def delete_shelf(
        self, board: Board, actor_id: int, shelf: Shelf, reason: str
    ) -> None: ...
    async def replace_policies(
        self,
        board: Board,
        actor_id: int,
        shelf_id: UUID | None,
        form: BoardPoliciesForm | ShelfPoliciesForm,
    ) -> None: ...
    async def lock_active_user(self, user_id: int) -> bool: ...
    async def join_member(self, board: Board, user_id: int, grade_id: UUID) -> BoardMember: ...
    async def invite_member(
        self, board: Board, actor_user_id: int, user_id: int, grade_id: UUID, reason: str
    ) -> BoardMemberData: ...
    async def leave_member(self, board: Board, member: BoardMember) -> None: ...
    async def transfer_ownership(
        self, board: Board, owner: BoardMember, target: BoardMember, reason: str
    ) -> None: ...
    async def delete_board(self, board: Board) -> None: ...
    async def read_board(self, board_id: UUID, *, locked: bool = False) -> Board | None: ...
    async def member_details(self, board_id: UUID, user_id: int) -> BoardMemberData | None: ...
    async def list_members(
        self,
        board_id: UUID,
        query: BoardMembersQuery,
        *,
        moderation_only: bool,
        before: tuple[datetime, int] | None,
    ) -> list[BoardMemberData]: ...
    async def update_member(
        self, board: Board, member: BoardMember, actor_user_id: int, form: BoardMemberPatchForm
    ) -> BoardMemberData: ...
    async def list_member_audit(
        self, board_id: UUID, query: BoardAuditQuery, *, before: tuple[datetime, UUID] | None
    ) -> list[BoardMemberAudit]: ...
    async def initialize(self, board: Board, user_id: int, interest_ids: list[int]) -> None: ...


class BoardRepository(Protocol):
    def transaction(
        self,
        *,
        write: bool = True,
        create_slug: str | None = None,
        deleting: bool = False,
        snapshot: bool = False,
    ) -> AbstractAsyncContextManager[BoardTransaction]: ...
    async def list_visible(
        self,
        user_id: int | None,
        *,
        limit: int,
        q: str,
        interest_id: str | None,
        mine: bool,
        before: tuple[datetime, UUID] | None,
    ) -> tuple[
        list[Board], dict[UUID, list[str]], dict[UUID, dict[str, BoardMediaSummary]], bool
    ]: ...
    async def home_data(
        self, user_id: int | None, *, board_id: UUID | None = None, slug: str | None = None
    ) -> BoardHomeData | None: ...
