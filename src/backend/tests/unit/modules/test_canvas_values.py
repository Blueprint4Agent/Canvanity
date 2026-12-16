"""HTTP를 거치지 않는 캔버스·댓글 입력도 같은 저장 규칙을 지킨다."""

import asyncio
from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.modules.community.canvas.domain.text import CanvasSummary, CanvasTitle
from app.modules.community.canvas.module import CanvasModuleImpl
from app.modules.community.canvas_comment.domain.text import CommentBody
from app.modules.community.canvas_comment.module import CanvasCommentModuleImpl
from app.modules.community.common.domain.canvas import utc_now
from app.usecases.canvas import (
    change_canvas,
    change_canvas_comment,
    create_canvas,
    create_canvas_comment,
)


@pytest.mark.parametrize(
    "value_type,limit", [(CanvasTitle, 200), (CanvasSummary, 500), (CommentBody, 5000)]
)
def test_text_limit_applies_after_trimming(value_type, limit):
    text = "가" * limit
    value = value_type(f" {text}\n")
    assert value.value == text
    with pytest.raises(FrozenInstanceError):
        value.value = "수정"
    for invalid in (text + "가", None, 0):
        with pytest.raises(ValueError):
            value_type(invalid)


@pytest.mark.parametrize(
    "fields",
    [
        {"title": "  "},
        {"summary": "가" * 501},
        {"visibility": "private"},
        {"tag_ids": [uuid4()] * 2},
        {"tag_ids": [uuid4() for _ in range(11)]},
        {"tag_ids": ["bad-id"]},
    ],
)
def test_canvas_use_cases_validate_before_opening_transaction(fields):
    repo = MagicMock()
    module = CanvasModuleImpl(AsyncMock(), repo)
    create = create_canvas.Input(1, uuid4(), shelf_id=uuid4(), **({"title": "제목"} | fields))
    patch = change_canvas.Input(1, uuid4(), expected_revision=0, **fields)
    with pytest.raises(ValueError):
        asyncio.run(create_canvas.CreateCanvas(module).execute(create))
    with pytest.raises(ValueError):
        asyncio.run(change_canvas.ChangeCanvas(module).execute(patch))
    repo.transaction.assert_not_called()


def test_canvas_values_are_normalized_without_mutating_input_or_filling_missing_patch_fields():
    repo, access, tx = MagicMock(), AsyncMock(), AsyncMock()
    repo.transaction.return_value.__aenter__.return_value = tx
    board = SimpleNamespace(id=uuid4(), status="active")
    member = SimpleNamespace(status="active")
    canvas = MagicMock(status="draft", revision=0, trashed_at=None)
    access.board.return_value = board, member
    access.context.return_value = board, member, canvas
    access.capabilities = MagicMock()
    tx.create.return_value = canvas
    tx.publication.return_value = None
    module = CanvasModuleImpl(access, repo)
    form = create_canvas.Input(
        1, board.id, shelf_id=uuid4(), title=" 제목 ", summary=" 요약 ", tag_ids=[uuid4()]
    )
    asyncio.run(create_canvas.CreateCanvas(module).execute(form))
    saved = tx.create.await_args.args[-1]
    assert (saved.title, saved.summary) == ("제목", "요약")
    assert form.title == " 제목 "
    assert saved.tag_ids == form.tag_ids and saved.tag_ids is not form.tag_ids
    change = change_canvas.ChangeCanvas(module)
    with pytest.raises(ValueError):
        asyncio.run(change.execute(change_canvas.Input(1, canvas.id, expected_revision=0)))
    patch = change_canvas.Input(1, canvas.id, expected_revision=0, summary="  ", tag_ids=[])
    asyncio.run(change.execute(patch))
    saved = tx.patch.await_args.args[-1]
    assert (saved.title, saved.summary, saved.tag_ids) == (None, "", [])


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"body": " "},
        {"body": "x" * 5001},
        {"body": "댓글", "reason": "사유"},
        {"body": "댓글", "status": "hidden", "reason": "사유"},
        {"status": "hidden"},
        {"status": "hidden", "reason": " "},
        {"status": "deleted", "reason": "사유"},
    ],
)
def test_comment_edit_and_moderation_are_exclusive(fields):
    repo = MagicMock()
    module = CanvasCommentModuleImpl(AsyncMock(), repo)
    operation = change_canvas_comment.ChangeCanvasComment(module)
    with pytest.raises(ValueError):
        data = change_canvas_comment.Input(1, uuid4(), uuid4(), expected_revision=0, **fields)
        asyncio.run(operation.execute(data))
    repo.transaction.assert_not_called()


def test_comment_create_edit_and_delete_use_distinct_inputs():
    repo, access, tx = MagicMock(), AsyncMock(), AsyncMock()
    repo.transaction.return_value.__aenter__.return_value = tx
    context = access.read_context.return_value
    context.actions = {"create_comment": True}
    context.member.status = context.board.status = "active"
    row = SimpleNamespace(
        id=uuid4(),
        canvas_id=uuid4(),
        author_id=1,
        status="visible",
        body="댓글",
        revision=1,
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    tx.add_comment.return_value = tx.comment.return_value = row
    module = CanvasCommentModuleImpl(access, repo)
    create = create_canvas_comment.CreateCanvasComment(module)
    with pytest.raises(ValueError):
        asyncio.run(create.execute(create_canvas_comment.Input(1, row.canvas_id, body=" ")))
    repo.transaction.assert_not_called()
    asyncio.run(create.execute(create_canvas_comment.Input(1, row.canvas_id, body=" 댓글 ")))
    tx.add_comment.assert_awaited_once_with(row.canvas_id, 1, "댓글")
    change = change_canvas_comment.ChangeCanvasComment(module)
    patch = {"expected_revision": 1, "body": " 수정 "}
    revision = {"expected_revision": 1}
    for fields, delete in ((patch, True), (revision, False), (revision, "false")):
        with pytest.raises(ValueError):
            asyncio.run(
                change.execute(
                    change_canvas_comment.Input(1, row.canvas_id, row.id, delete=delete, **fields)
                )
            )
    asyncio.run(change.execute(change_canvas_comment.Input(1, row.canvas_id, row.id, **patch)))
    tx.change_comment.assert_awaited_once_with(
        row, body="수정", status=None, actor_id=1, reason=None
    )

    context.member.role = "moderator"
    moderate = change_canvas_comment.Input(
        2, row.canvas_id, row.id, expected_revision=1, status="hidden", reason=" 사유 "
    )
    asyncio.run(change.execute(moderate))
    tx.change_comment.assert_awaited_with(
        row, body=None, status="hidden", actor_id=2, reason="사유"
    )
    asyncio.run(
        change.execute(
            change_canvas_comment.Input(1, row.canvas_id, row.id, delete=True, **revision)
        )
    )
    tx.change_comment.assert_awaited_with(row, body=None, status="deleted", actor_id=1, reason=None)
