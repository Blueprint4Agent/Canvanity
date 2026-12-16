"""Exercise access decisions through the read contracts without persistence."""

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, call
from uuid import uuid4

import pytest

from app.common.community_errors import CanvasErrorCode
from app.modules.community.common.domain.board_permission import BoardPermissions
from app.modules.community.common.domain.canvas_access import (
    BoardAccessReader,
    CanvasAccess,
    CanvasAccessReader,
)
from app.modules.community.common.exceptions import CanvasException


def test_shelf_read_override_gates_every_action_even_for_staff():
    board = SimpleNamespace(id=uuid4(), status="active", visibility="public")
    shelf_id = uuid4()
    member = SimpleNamespace(board_id=board.id, role="moderator", status="active")
    public = SimpleNamespace(board_id=board.id, audience="public")
    staff = SimpleNamespace(board_id=board.id, audience="members", staff_only=True)
    policies = {"read_canvas": public, "create_comment": staff, "react": staff}
    permissions = BoardPermissions()
    allowed = permissions.shelf_capabilities(board, member, shelf_id, {}, policies, {})
    assert allowed["react"] and allowed["create_comment"]

    restricted = SimpleNamespace(
        board_id=board.id,
        audience="members",
        staff_only=False,
        staff_bypass=False,
        min_grade_id=uuid4(),
    )
    member.grade_id = uuid4()
    overrides = {(shelf_id, "read_canvas"): restricted}
    assert not any(
        permissions.shelf_capabilities(board, member, shelf_id, {}, policies, overrides).values()
    )


def _reader():
    reader = Mock(spec=CanvasAccessReader)
    reader.board = Mock(spec=BoardAccessReader)
    board_id = uuid4()
    reader.board_id.return_value = board_id
    reader.board.locked_board.return_value = SimpleNamespace(
        id=board_id, status="active", visibility="public"
    )
    reader.board.member.return_value = SimpleNamespace(
        board_id=board_id, status="active", role="member"
    )
    reader.board.lock_active_user.return_value = True
    reader.canvas.return_value = SimpleNamespace(
        id=uuid4(), shelf_id=uuid4(), author_id=4, status="draft", visibility="public"
    )
    reader.publication.return_value = SimpleNamespace(visibility="public")
    reader.board.grades.return_value = []
    reader.board.policy_rows.return_value = (
        {"read_canvas": SimpleNamespace(board_id=board_id, audience="public")},
        {},
    )
    return reader


def test_publication_action_uses_current_policy_after_locks_in_order():
    access = CanvasAccess(BoardPermissions())
    reader = _reader()
    board_id, canvas_id = reader.board_id.return_value, reader.canvas.return_value.id
    context = asyncio.run(
        access.read_context(
            reader, 5, canvas_id, view="publication", write=True, metadata_only=True
        )
    )
    assert context.actions["read_canvas"] and not context.actions["react"]
    assert reader.mock_calls == [
        call.board_id(canvas_id),
        call.board.locked_board(board_id),
        call.board.member(board_id, 5),
        call.board.lock_active_user(5),
        call.canvas(canvas_id, locked=True, shared=False),
        call.publication(canvas_id, metadata_only=True),
        call.board.grades(board_id),
        call.board.policy_rows(board_id),
    ]


def test_owner_draft_never_loads_publication_or_shelf_actions():
    reader = _reader()
    context = asyncio.run(
        CanvasAccess(BoardPermissions()).read_context(
            reader, 4, reader.canvas.return_value.id, write=True
        )
    )
    assert context.publication is None and not context.actions
    reader.publication.assert_not_awaited()
    reader.board.grades.assert_not_awaited()
    reader.board.policy_rows.assert_not_awaited()


@pytest.mark.parametrize("restricted", ["canvas", "publication"])
def test_members_only_draft_or_snapshot_conceals_publication_from_nonmember(restricted):
    reader = _reader()
    reader.board.read_board.return_value = reader.board.locked_board.return_value
    getattr(reader, restricted).return_value.visibility = "members"
    with pytest.raises(CanvasException) as caught:
        asyncio.run(
            CanvasAccess(BoardPermissions()).read_context(
                reader, None, reader.canvas.return_value.id, view="publication"
            )
        )
    assert caught.value.code == CanvasErrorCode.NOT_FOUND
    reader.board.policy_rows.assert_not_awaited()
