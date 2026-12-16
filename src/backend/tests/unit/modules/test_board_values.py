"""HTTP 검증을 거치지 않는 보드·등급·셸프 입력의 계약."""

import asyncio
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from app.common.community_errors import BoardErrorCode, ShelfErrorCode
from app.modules.community.board.domain.interest_selection import InterestSelection
from app.modules.community.board.domain.name import BoardName
from app.modules.community.board.domain.slug import BoardSlug
from app.modules.community.board.module import BoardModuleImpl
from app.modules.community.board_grade.domain.name import GradeName
from app.modules.community.board_grade.module import BoardGradeModuleImpl
from app.modules.community.common.exceptions import BoardException, ShelfException
from app.modules.community.common.repository.board import BoardRepository, BoardTransaction
from app.modules.community.shelf.domain.name import ShelfName
from app.modules.community.shelf.domain.slug import ShelfSlug
from app.modules.community.shelf.module import ShelfModuleImpl
from app.usecases.board import change_grade, create_board, create_grade, update_board
from app.usecases.shelf import change_shelf, create_shelf


@pytest.mark.parametrize(
    ("value_type", "limit"), [(BoardName, 80), (GradeName, 30), (ShelfName, 80)]
)
def test_name_limit_applies_after_trimming(value_type, limit):
    name = value_type("  " + "가" * limit + "  ")
    assert name.value == "가" * limit
    with pytest.raises(FrozenInstanceError):
        name.value = "변경"
    for invalid in ("  ", "가" * (limit + 1), None):
        with pytest.raises(BoardException):
            value_type(invalid)


@pytest.mark.parametrize("value_type", [BoardSlug, ShelfSlug])
def test_slug_normalizes_whitespace_but_does_not_change_case(value_type):
    assert value_type("  dev-2026  ").value == "dev-2026"
    assert value_type("a" * 64).value == "a" * 64
    for invalid in ("ab", "a" * 65, "a--b", "ABC", "a b", "a_b", "-abc", "xyz-"):
        with pytest.raises(BoardException):
            value_type(invalid)


@pytest.mark.parametrize("slug", ["new", "settings", "admin", "by-slug"])
def test_reserved_addresses_apply_only_to_boards(slug):
    assert ShelfSlug(slug).value == slug
    with pytest.raises(BoardException):
        BoardSlug(f" {slug} ")


def test_interest_selection_preserves_order_without_retaining_the_input_list():
    values = [" art ", "science", "design"]
    selection = InterestSelection(values)
    values.clear()
    assert selection.value == ("art", "science", "design")
    assert InterestSelection([]).value == ()
    for invalid in (["a", " a "], ["a", "b", "c", "d"], [" "], ["a" * 41], "art"):
        with pytest.raises(BoardException) as error:
            InterestSelection(invalid)
        assert error.value.code == BoardErrorCode.INVALID_INTEREST


@pytest.mark.parametrize(
    "changes",
    [
        {"name": " "},
        {"slug": " admin "},
        {"interest_ids": ["art", " art"]},
        {"visibility": "private", "join_policy": "open"},
    ],
)
def test_invalid_direct_creation_cannot_open_a_transaction(changes):
    repository = Mock(spec=BoardRepository)
    use_case = create_board.CreateBoard(BoardModuleImpl(Mock(), repository))
    with pytest.raises(BoardException):
        data = create_board.Input(1, **{"name": "보드", "slug": "board", **changes})
        asyncio.run(use_case.execute(data))
    repository.transaction.assert_not_called()


def test_direct_creation_uses_normalized_values_for_uniqueness_lookup_and_write():
    repository = MagicMock(spec=BoardRepository)
    tx = Mock(spec=BoardTransaction)
    repository.transaction.return_value.__aenter__.return_value = tx
    tx.lock_creator.return_value = True
    tx.owned_count.return_value = 0
    tx.slug_exists.return_value = False
    tx.active_interests.return_value = {"art": SimpleNamespace(id=7)}
    board = SimpleNamespace(
        id=uuid4(),
        owner_id=1,
        name="미술",
        slug="art",
        description="",
        visibility="public",
        join_policy="open",
        status="active",
        revision=0,
        created_at=datetime.now(UTC),
    )
    tx.create_board.return_value = board
    use_case = create_board.CreateBoard(BoardModuleImpl(Mock(), repository))
    data = create_board.Input(1, name=" 미술 ", slug=" art ", interest_ids=[" art "])
    result = asyncio.run(use_case.execute(data))
    repository.transaction.assert_called_once_with(create_slug="art")
    tx.slug_exists.assert_awaited_once_with("art")
    tx.active_interests.assert_awaited_once_with(["art"])
    saved = tx.create_board.await_args.args[1]
    assert (saved.name, saved.slug, saved.interest_ids) == ("미술", "art", ["art"])
    tx.initialize.assert_awaited_once_with(board, 1, [7])
    assert result.value.interest_ids == ["art"]


def test_direct_grade_and_shelf_writes_and_board_updates_validate_before_storage():
    repository = Mock(spec=BoardRepository)
    boards = update_board.UpdateBoard(BoardModuleImpl(Mock(), repository))
    grades = BoardGradeModuleImpl(Mock(), repository)
    shelves = ShelfModuleImpl(Mock(), repository)
    meta = {"expected_revision": 0, "reason": "운영 변경"}
    with pytest.raises(BoardException):
        data = update_board.Input(1, uuid4(), **meta, interest_ids=["art", " art "])
        asyncio.run(boards.execute(data))
    with pytest.raises(BoardException):
        data = create_grade.Input(1, uuid4(), **meta, name="  ", rank=1)
        asyncio.run(create_grade.CreateGrade(grades).execute(data))
    with pytest.raises(BoardException):
        data = change_grade.Input(1, uuid4(), uuid4(), **meta, name="a" * 31)
        asyncio.run(change_grade.ChangeGrade(grades).execute(data))
    with pytest.raises(BoardException):
        data = create_shelf.Input(1, uuid4(), **meta, name=" ", slug="valid")
        asyncio.run(create_shelf.CreateShelf(shelves).execute(data))
    with pytest.raises(BoardException):
        data = change_shelf.Input(1, uuid4(), **meta, slug="bad--slug")
        asyncio.run(change_shelf.ChangeShelf(shelves).execute(data))
    repository.transaction.assert_not_called()


def test_direct_writes_check_normalized_grade_and_shelf_uniqueness():
    repository = MagicMock(spec=BoardRepository)
    tx = Mock(spec=BoardTransaction)
    repository.transaction.return_value.__aenter__.return_value = tx
    board_id = uuid4()
    tx.locked_board.return_value = SimpleNamespace(id=board_id, revision=0)
    tx.grades.return_value = [SimpleNamespace(name="운영진", rank=1)]
    tx.shelves.return_value = [SimpleNamespace(slug="general")]
    grade = create_grade.Input(
        1, board_id, expected_revision=0, reason="등급 추가", name=" 운영진 ", rank=2
    )
    grades = create_grade.CreateGrade(BoardGradeModuleImpl(Mock(), repository))
    with pytest.raises(BoardException) as grade_error:
        asyncio.run(grades.execute(grade))
    assert grade_error.value.code == BoardErrorCode.GRADE_NAME_TAKEN
    tx.create_grade.assert_not_awaited()
    shelf = create_shelf.Input(
        1, board_id, expected_revision=0, reason="셸프 추가", name="공용", slug=" general "
    )
    shelves = create_shelf.CreateShelf(ShelfModuleImpl(Mock(), repository))
    with pytest.raises(ShelfException) as shelf_error:
        asyncio.run(shelves.execute(shelf))
    assert shelf_error.value.code == ShelfErrorCode.SLUG_TAKEN
    tx.create_shelf.assert_not_awaited()
