"""Opt-in real PostgreSQL migrations and aggregate races, isolated from application tables."""

import asyncio
import os
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from alembic import command
from app.common.community_errors import (
    AssetException,
    AuthErrorCode,
    AuthException,
    BoardErrorCode,
    BoardException,
    CanvasErrorCode,
    CanvasException,
    ShelfErrorCode,
    ShelfException,
)
from app.common.domain.community.board import (
    ACTIONS,
    BoardCreateForm,
    BoardDeleteForm,
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardMemberInviteForm,
    BoardMemberPatchForm,
    BoardOwnershipTransferForm,
    BoardPoliciesForm,
    BoardSettingsPatchForm,
    PolicyChangeForm,
    ShelfCreateForm,
    ShelfOrderForm,
    ShelfPoliciesForm,
)
from app.common.domain.community.board_policy import ActionPolicy, ShelfPolicyActions
from app.common.domain.community.canvas import CanvasCreateForm, CanvasPatchForm, CanvasRevisionForm
from app.config.runtime import database_config
from app.infrastructure.database.migrations import _build_alembic_config
from app.infrastructure.object_storage.identity import StorageLocation
from app.infrastructure.object_storage.local import LocalObjectStorage
from app.modules.community.account.exceptions import BoardOwnershipRequired
from app.modules.community.asset.module import AssetModuleImpl
from app.modules.community.board.module import BoardModuleImpl
from app.modules.community.board_grade.module import BoardGradeModuleImpl
from app.modules.community.board_membership.module import BoardMembershipModuleImpl
from app.modules.community.canvas.module import CanvasModuleImpl
from app.modules.community.cleanup.infrastructure.storage import CleanupStorage
from app.modules.community.cleanup.module import AssetCleanupModuleImpl
from app.modules.community.common.domain.board_permission import BoardPermissions
from app.modules.community.common.domain.canvas_access import CanvasAccess
from app.modules.community.common.infrastructure.asset_repository import AssetRepository
from app.modules.community.common.infrastructure.board_repository import (
    BoardRepository,
    BoardTransaction,
)
from app.modules.community.common.infrastructure.canvas_repository import CanvasRepository
from app.modules.community.common.infrastructure.image import WebPImageEncoder
from app.modules.community.common.infrastructure.image_storage import PrivateImageStorage
from app.modules.community.common.infrastructure.schema import (
    Asset,
    AssetDeletionOutbox,
    Board,
    BoardLayout,
    BoardMember,
    BoardMemberAudit,
    BoardMemberGrade,
    Canvas,
    CanvasAssetRef,
    CanvasDocument,
    Shelf,
    ShelfPolicy,
)
from app.modules.community.shelf.module import ShelfModuleImpl
from app.modules.user.common.infrastructure.schema import User
from tests.fixtures.community_deletion import delete_account
from tests.fixtures.community_image import encoded_image

pytestmark = [
    pytest.mark.primary_data,
    pytest.mark.skipif(
        os.environ.get("CANVANITY_TEST_POSTGRES") != "1",
        reason="explicit local PostgreSQL probe only",
    ),
]


async def assert_grade_management(test_db, user_id, board_id):
    service = BoardGradeModuleImpl(BoardPermissions(), BoardRepository(test_db))
    initial = await service.list(user_id, board_id)
    first, second, third = [g.id for g in initial.items]
    changes = await asyncio.gather(
        *[
            service.change(
                user_id,
                board_id,
                grade_id,
                BoardGradePatchForm(
                    expected_revision=initial.board_revision,
                    reason="동시 기본값 변경",
                    is_default=True,
                ),
            )
            for grade_id in (second, third)
        ],
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in changes) == 1
    assert (
        sum(
            isinstance(item, BoardException)
            and item.code.error == BoardErrorCode.CONFLICT.code.error
            for item in changes
        )
        == 1
    )
    current = await service.list(user_id, board_id)
    assert current.board_revision == initial.board_revision + 1
    assert sum(g.is_default for g in current.items) == 1
    async with test_db() as db:
        # Both the default and rank constraints remain immediate throughout the operations.
        non_default = next(g.id for g in current.items if not g.is_default)
        with pytest.raises(IntegrityError):
            await db.execute(
                text("UPDATE board_member_grades SET is_default=true WHERE id=:id"),
                {"id": non_default},
            )
        await db.rollback()
        with pytest.raises(IntegrityError):
            await db.execute(
                text("UPDATE board_member_grades SET rank=0 WHERE id=:id"), {"id": second}
            )
        await db.rollback()
        shelf_id = await db.scalar(
            select(Shelf.id).where(Shelf.board_id == board_id, Shelf.slug == "general")
        )
        db.add(
            ShelfPolicy(
                board_id=board_id,
                shelf_id=shelf_id,
                action="read_canvas",
                audience="members",
                min_grade_id=first,
                staff_only=False,
                staff_bypass=True,
            )
        )
        await db.commit()
    added = await service.create(
        user_id,
        board_id,
        BoardGradeCreateForm(
            expected_revision=current.board_revision,
            reason="정수 최대 순위",
            name="최상위",
            rank=2**31 - 1,
        ),
    )
    ids = [added.grade.id, third, second, first]
    reordered = await service.reorder(
        user_id,
        board_id,
        BoardGradeOrderForm(
            expected_revision=added.board_revision,
            reason="유니크 순위 교환",
            grade_ids=ids,
        ),
    )
    assert [g.id for g in reordered.items] == ids and [g.rank for g in reordered.items] == [
        0,
        10,
        20,
        30,
    ]
    with patch(
        "sqlalchemy.ext.asyncio.AsyncSession.commit", side_effect=SQLAlchemyError("commit failed")
    ):
        with pytest.raises(BoardException) as rejected:
            await service.delete(
                user_id,
                board_id,
                first,
                BoardGradeDeleteForm(
                    expected_revision=reordered.board_revision,
                    reason="롤백 검증",
                    replacement_grade_id=second,
                ),
            )
        assert rejected.value.code.error == BoardErrorCode.UNAVAILABLE.code.error
    assert await service.list(user_id, board_id) == reordered
    async with test_db() as db:
        assert all(
            m.grade_id == first
            for m in (
                await db.scalars(select(BoardMember).where(BoardMember.board_id == board_id))
            ).all()
        )
        assert (
            await db.scalar(
                select(func.count())
                .select_from(BoardMemberAudit)
                .where(
                    BoardMemberAudit.board_id == board_id,
                    BoardMemberAudit.action == "grade_deleted",
                )
            )
            == 0
        )
    # Delete the current default and prove all reference scopes move in the same transaction.
    selected = await service.change(
        user_id,
        board_id,
        first,
        BoardGradePatchForm(
            expected_revision=reordered.board_revision,
            reason="삭제 전 기본값",
            is_default=True,
        ),
    )
    deleted = await service.delete(
        user_id,
        board_id,
        first,
        BoardGradeDeleteForm(
            expected_revision=selected.board_revision,
            reason="참조 대체",
            replacement_grade_id=second,
        ),
    )
    assert next(g for g in deleted.items if g.id == second).is_default
    async with test_db() as db:
        assert await db.get(BoardMemberGrade, first) is None
        assert all(
            m.grade_id == second
            for m in (
                await db.scalars(select(BoardMember).where(BoardMember.board_id == board_id))
            ).all()
        )
        assert (
            await db.scalar(
                text(
                    "SELECT count(*) FROM board_policies WHERE board_id=:board AND min_grade_id=:grade"
                ),
                {"board": board_id, "grade": first},
            )
            == 0
        )
        assert (
            await db.scalar(
                select(ShelfPolicy.min_grade_id).where(
                    ShelfPolicy.board_id == board_id, ShelfPolicy.action == "read_canvas"
                )
            )
            == second
        )
        audit = await db.scalar(
            select(BoardMemberAudit).where(
                BoardMemberAudit.board_id == board_id, BoardMemberAudit.action == "grade_deleted"
            )
        )
        assert audit.changes["reassigned_members"] == 2
        assert (
            audit.changes["reassigned_board_policies"] > 0
            and audit.changes["reassigned_shelf_policies"] == 1
        )


async def assert_member_invitations(test_db, user_id, board_id):
    service = BoardMembershipModuleImpl(BoardPermissions(), BoardRepository(test_db))
    boards = BoardModuleImpl(BoardPermissions(), BoardRepository(test_db))
    async with test_db() as db:
        board = await db.get(Board, board_id)
        board.visibility, board.join_policy = "private", "invite"
        target = User(
            email="pg-invite@example.com",
            name="Invitee",
            role="admin",
            is_active=True,
            is_verified=True,
        )
        db.add(target)
        await db.commit()
        target_id = target.id
    home = await boards.home(user_id, board_id=board_id)
    default_id = next(g.id for g in home.grades if g.is_default)
    form = BoardMemberInviteForm(
        user_id=target_id, expected_revision=home.board.revision, reason="동시 수동 초대"
    )
    results = await asyncio.gather(
        service.invite(user_id, board_id, form),
        service.invite(user_id, board_id, form),
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert (
        sum(
            isinstance(item, BoardException)
            and item.code.error == BoardErrorCode.CONFLICT.code.error
            for item in results
        )
        == 1
    )
    result = next(item for item in results if not isinstance(item, Exception))
    assert result.member.role == "member" and result.member.grade_id == default_id
    assert result.board_revision == home.board.revision + 1
    repeated = await service.invite(
        user_id, board_id, replace(form, expected_revision=result.board_revision)
    )
    assert repeated == result
    async with test_db() as db:
        rows = (
            await db.scalars(
                select(BoardMemberAudit).where(
                    BoardMemberAudit.board_id == board_id,
                    BoardMemberAudit.action == "member_invited",
                )
            )
        ).all()
        assert (
            len(rows) == 1
            and rows[0].actor_user_id == user_id
            and rows[0].target_user_id == target_id
        )
    await service.leave(target_id, board_id)

    # Observe PostgreSQL's actual blocker PID rather than infer locking from a delay.
    for operation in ("deactivate", "delete"):
        async with test_db() as db:
            target = User(
                email=f"pg-invite-{operation}@example.com",
                name="Racing target",
                role="user",
                is_active=True,
                is_verified=True,
            )
            db.add(target)
            await db.commit()
            target_id = target.id
        before = await boards.home(user_id, board_id=board_id)
        entered = asyncio.Event()
        pids = []
        original = BoardTransaction.lock_active_user

        async def observed(
            tx,
            target_user_id,
            *,
            observed_pids=pids,
            observed_entered=entered,
            observed_original=original,
        ):
            observed_pids.append(await tx._db.scalar(text("SELECT pg_backend_pid()")))
            observed_entered.set()
            return await observed_original(tx, target_user_id)

        async with test_db() as blocker:
            target = await blocker.scalar(
                select(User).where(User.id == target_id).with_for_update()
            )
            if operation == "delete":
                await blocker.delete(target)
            else:
                target.is_active = False
            await blocker.flush()
            with patch.object(BoardTransaction, "lock_active_user", new=observed):
                pending = asyncio.create_task(
                    service.invite(
                        user_id,
                        board_id,
                        BoardMemberInviteForm(
                            user_id=target_id,
                            expected_revision=before.board.revision,
                            reason="계정 상태 경쟁",
                        ),
                    )
                )
                try:
                    async with asyncio.timeout(5):
                        await entered.wait()
                        while True:
                            async with test_db() as observer:
                                blocked = await observer.scalar(
                                    text("SELECT cardinality(pg_blocking_pids(:pid)) > 0"),
                                    {"pid": pids[0]},
                                )
                            if blocked:
                                break
                            assert not pending.done(), (
                                "Invitee check did not wait for the account row lock"
                            )
                            await asyncio.sleep(0.01)
                    await blocker.commit()
                    with pytest.raises(BoardException) as rejected:
                        await asyncio.wait_for(pending, timeout=5)
                    assert rejected.value.code.error == BoardErrorCode.INVITEE_NOT_FOUND.code.error
                finally:
                    if not pending.done():
                        pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
        async with test_db() as db:
            assert await db.get(BoardMember, (board_id, target_id)) is None
            assert (await db.get(Board, board_id)).revision == before.board.revision
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(BoardMemberAudit)
                    .where(
                        BoardMemberAudit.board_id == board_id,
                        BoardMemberAudit.target_user_id == target_id,
                    )
                )
                == 0
            )


async def assert_board_settings(test_db, user_id, board_id, member_id):
    service = BoardModuleImpl(BoardPermissions(), BoardRepository(test_db))
    before = await service.home(user_id, board_id=board_id)
    member_before = await service.home(member_id, board_id=board_id)
    assert len(member_before.shelves) == 2
    results = await asyncio.gather(
        *[
            service.update(
                user_id,
                board_id,
                BoardSettingsPatchForm(
                    expected_revision=before.board.revision,
                    reason="동시 보드 설정",
                    name=f"설정 {index}",
                    interest_ids=ids,
                ),
            )
            for index, ids in enumerate((["ai"], ["development", "ai"]))
        ],
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert (
        sum(
            isinstance(item, BoardException)
            and item.code.error == BoardErrorCode.CONFLICT.code.error
            for item in results
        )
        == 1
    )
    winner = next(item for item in results if not isinstance(item, Exception))
    saved = await service.home(user_id, board_id=board_id)
    assert saved.board == winner.board and saved.board.revision == before.board.revision + 1
    async with test_db() as db:
        audits = (
            await db.scalars(
                select(BoardMemberAudit).where(
                    BoardMemberAudit.board_id == board_id,
                    BoardMemberAudit.action == "board_updated",
                )
            )
        ).all()
        assert (
            len(audits) == 1
            and audits[0].changes["after"]["interest_ids"] == winner.board.interest_ids
        )
    with patch(
        "sqlalchemy.ext.asyncio.AsyncSession.commit", side_effect=SQLAlchemyError("commit failed")
    ):
        with pytest.raises(BoardException) as rejected:
            await service.update(
                user_id,
                board_id,
                BoardSettingsPatchForm(
                    expected_revision=winner.board_revision,
                    reason="설정 롤백",
                    name="저장 실패",
                    interest_ids=[],
                    visibility="public",
                    status="archived",
                ),
            )
        assert rejected.value.code.error == BoardErrorCode.UNAVAILABLE.code.error
    assert await service.home(user_id, board_id=board_id) == saved
    async with test_db() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(BoardMemberAudit)
                .where(
                    BoardMemberAudit.board_id == board_id,
                    BoardMemberAudit.action == "board_updated",
                )
            )
            == 1
        )
    archived = await service.update(
        user_id,
        board_id,
        BoardSettingsPatchForm(
            expected_revision=winner.board_revision,
            reason="보관",
            status="archived",
        ),
    )
    with pytest.raises(BoardException) as rejected:
        await service.update(
            user_id,
            board_id,
            BoardSettingsPatchForm(
                expected_revision=archived.board_revision,
                reason="복원 없는 변경",
                name="거부",
            ),
        )
    assert rejected.value.code.error == BoardErrorCode.FORBIDDEN.code.error
    public = await service.update(
        user_id,
        board_id,
        BoardSettingsPatchForm(
            expected_revision=archived.board_revision,
            reason="명시적 복원/공개",
            status="active",
            visibility="public",
        ),
    )
    # The general Shelf has an explicit members read policy from the grade probe.
    anonymous = await service.home(None, board_id=board_id)
    assert len(anonymous.shelves) == 1 and anonymous.shelves[0].slug == "notice"
    private = await service.update(
        user_id,
        board_id,
        BoardSettingsPatchForm(
            expected_revision=public.board_revision,
            reason="비공개",
            visibility="private",
            join_policy="invite",
        ),
    )
    member_after = await service.home(member_id, board_id=board_id)
    assert len(member_after.shelves) == 2 and member_after.membership == member_before.membership
    repeated = await service.update(
        user_id,
        board_id,
        BoardSettingsPatchForm(
            expected_revision=private.board_revision,
            reason="동일 값",
            name=private.board.name,
        ),
    )
    assert repeated == private


async def assert_shelf_management(test_db, owner_id, board_id, other_id, other_grade):
    service = ShelfModuleImpl(BoardPermissions(), BoardRepository(test_db))
    initial = await service.list(owner_id, board_id, manage=True)
    results = await asyncio.gather(
        *[
            service.create(
                owner_id,
                board_id,
                ShelfCreateForm(
                    expected_revision=initial.board_revision,
                    reason="동시 분류 생성",
                    name="프로젝트",
                    slug="projects",
                ),
            )
            for _ in range(2)
        ],
        return_exceptions=True,
    )
    assert sum(not isinstance(result, Exception) for result in results) == 1
    assert (
        sum(
            isinstance(result, BoardException)
            and result.code.error == BoardErrorCode.CONFLICT.code.error
            for result in results
        )
        == 1
    )
    created = next(result for result in results if not isinstance(result, Exception))
    shelf_id = created.shelf.id
    async with test_db() as db:
        own_grade = (await db.get(BoardMember, (board_id, owner_id))).grade_id
        with pytest.raises(IntegrityError):
            await db.execute(
                text(
                    "INSERT INTO shelves(id, board_id, name, slug, purpose, sort_order, created_at) VALUES (:id, :board, 'duplicate', 'projects', 'general', 3, now())"
                ),
                {"id": uuid4(), "board": board_id},
            )
        await db.rollback()
        with pytest.raises(IntegrityError):
            await db.execute(
                text(
                    "INSERT INTO shelf_policies(board_id, shelf_id, action, audience, min_grade_id) VALUES (:board, :shelf, 'react', 'members', :grade)"
                ),
                {"board": board_id, "shelf": shelf_id, "grade": other_grade},
            )
        await db.rollback()
        with pytest.raises(IntegrityError):
            await db.execute(
                text(
                    "INSERT INTO shelf_policies(board_id, shelf_id, action, audience, min_grade_id) VALUES (:board, :shelf, 'react', 'members', :grade)"
                ),
                {"board": other_id, "shelf": shelf_id, "grade": other_grade},
            )
        await db.rollback()
    current = await service.list(owner_id, board_id, manage=True)
    ids = [s.id for s in current.items][::-1]
    inherited = ShelfPolicyActions(**{action: None for action in ACTIONS})
    actions = replace(inherited, react=ActionPolicy(audience="members", min_grade_id=own_grade))
    results = await asyncio.gather(
        service.reorder(
            owner_id,
            board_id,
            ShelfOrderForm(
                expected_revision=current.board_revision, reason="동시 정렬", shelf_ids=ids
            ),
        ),
        service.set_shelf_policies(
            owner_id,
            shelf_id,
            ShelfPoliciesForm(
                expected_revision=current.board_revision, reason="동시 정책", actions=actions
            ),
        ),
        return_exceptions=True,
    )
    assert sum(not isinstance(result, Exception) for result in results) == 1
    assert (
        sum(
            isinstance(result, BoardException)
            and result.code.error == BoardErrorCode.CONFLICT.code.error
            for result in results
        )
        == 1
    )
    saved = await service.list(owner_id, board_id, manage=True)
    saved_policy = await service.shelf_policies(owner_id, shelf_id)
    saved_board_policy = await service.board_policies(owner_id, board_id)
    async with test_db() as db:
        audits = await db.scalar(
            select(func.count())
            .select_from(BoardMemberAudit)
            .where(BoardMemberAudit.board_id == board_id)
        )
    ordered = [s.id for s in saved.items][::-1]
    changed_actions = replace(
        saved_board_policy.actions,
        react=ActionPolicy(audience="members", staff_only=True, staff_bypass=False),
    )
    with patch(
        "sqlalchemy.ext.asyncio.AsyncSession.commit", side_effect=SQLAlchemyError("commit failed")
    ):
        for operation in (
            lambda: service.reorder(
                owner_id,
                board_id,
                ShelfOrderForm(
                    expected_revision=saved.board_revision, reason="정렬 롤백", shelf_ids=ordered
                ),
            ),
            lambda: service.set_shelf_policies(
                owner_id,
                shelf_id,
                ShelfPoliciesForm(
                    expected_revision=saved.board_revision,
                    reason="정책 롤백",
                    actions=inherited if saved_policy.actions.react else actions,
                ),
            ),
            lambda: service.set_board_policies(
                owner_id,
                board_id,
                BoardPoliciesForm(
                    expected_revision=saved.board_revision,
                    reason="기본 정책 롤백",
                    actions=changed_actions,
                ),
            ),
            lambda: service.delete(
                owner_id,
                shelf_id,
                PolicyChangeForm(expected_revision=saved.board_revision, reason="삭제 롤백"),
            ),
        ):
            with pytest.raises(BoardException) as rejected:
                await operation()
            assert rejected.value.code.error == BoardErrorCode.UNAVAILABLE.code.error
    assert await service.list(owner_id, board_id, manage=True) == saved
    assert await service.shelf_policies(owner_id, shelf_id) == saved_policy
    assert await service.board_policies(owner_id, board_id) == saved_board_policy
    async with test_db() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(BoardMemberAudit)
                .where(BoardMemberAudit.board_id == board_id)
            )
            == audits
        )
    await service.delete(
        owner_id,
        shelf_id,
        PolicyChangeForm(expected_revision=saved.board_revision, reason="분류 정리"),
    )
    async with test_db() as db:
        assert await db.get(Shelf, shelf_id) is None
        assert (
            await db.scalar(
                select(func.count())
                .select_from(ShelfPolicy)
                .where(ShelfPolicy.shelf_id == shelf_id)
            )
            == 0
        )
        assert await db.get(Board, other_id) is not None


async def assert_canvas_drafts(test_db, owner_id, board_id, other_id, other_grade):
    service = CanvasModuleImpl(CanvasAccess(BoardPermissions()), CanvasRepository(test_db))
    shelves = ShelfModuleImpl(BoardPermissions(), BoardRepository(test_db))
    current = await shelves.list(owner_id, board_id, manage=True)
    general = next(s.id for s in current.items if s.is_default)
    source = await shelves.create(
        owner_id,
        board_id,
        ShelfCreateForm(
            expected_revision=current.board_revision,
            reason="Canvas 소속",
            name="Canvas 분류",
            slug="canvas-drafts",
        ),
    )
    created = await service.create(
        owner_id, board_id, CanvasCreateForm(shelf_id=source.shelf.id, title="PostgreSQL 초안")
    )
    canvas_id = created.canvas.id
    assert created.canvas.revision == created.document_revision == 0
    async with test_db() as db:
        assert (
            await db.scalar(
                text("SELECT pg_typeof(document)::text FROM canvas_documents WHERE canvas_id=:id"),
                {"id": canvas_id},
            )
            == "jsonb"
        )
        assert (
            await db.scalar(
                text("SELECT pg_typeof(revision)::text FROM canvases WHERE id=:id"),
                {"id": canvas_id},
            )
            == "bigint"
        )
        foreign_shelf = await db.scalar(select(Shelf.id).where(Shelf.board_id == other_id).limit(1))
        with pytest.raises(IntegrityError):
            await db.execute(
                text("UPDATE canvases SET shelf_id=:shelf WHERE id=:id"),
                {"shelf": foreign_shelf, "id": canvas_id},
            )
        await db.rollback()
        with pytest.raises(IntegrityError):
            await db.execute(text("DELETE FROM shelves WHERE id=:id"), {"id": source.shelf.id})
        await db.rollback()
    changes = await asyncio.gather(
        *[
            service.change(owner_id, canvas_id, CanvasPatchForm(expected_revision=0, title=title))
            for title in ("첫 변경", "다른 변경")
        ],
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in changes) == 1
    assert (
        sum(
            isinstance(item, CanvasException)
            and item.code.error == CanvasErrorCode.CONFLICT.code.error
            for item in changes
        )
        == 1
    )
    saved = await service.get(owner_id, canvas_id)
    assert saved.canvas.revision == 1 and saved.document_revision == 0
    with patch(
        "sqlalchemy.ext.asyncio.AsyncSession.commit", side_effect=SQLAlchemyError("commit failed")
    ):
        for operation in (
            lambda: service.change(
                owner_id,
                canvas_id,
                CanvasPatchForm(expected_revision=1, shelf_id=general, title="이동 롤백"),
            ),
            lambda: service.trash(owner_id, canvas_id, CanvasRevisionForm(expected_revision=1)),
            lambda: service.create(
                owner_id, board_id, CanvasCreateForm(shelf_id=general, title="생성 롤백")
            ),
        ):
            with pytest.raises(CanvasException) as rejected:
                await operation()
            assert rejected.value.code.error == CanvasErrorCode.UNAVAILABLE.code.error
    assert await service.get(owner_id, canvas_id) == saved
    async with test_db() as db:
        assert await db.scalar(select(func.count()).select_from(Canvas)) == 1
        assert await db.scalar(select(func.count()).select_from(CanvasDocument)) == 1
    await service.trash(owner_id, canvas_id, CanvasRevisionForm(expected_revision=1))
    board_revision = (await shelves.list(owner_id, board_id, manage=True)).board_revision
    with pytest.raises(ShelfException) as rejected:
        await shelves.delete(
            owner_id,
            source.shelf.id,
            PolicyChangeForm(expected_revision=board_revision, reason="휴지통 포함"),
        )
    assert rejected.value.code.error == ShelfErrorCode.NOT_EMPTY.code.error
    restored = await service.restore(owner_id, canvas_id, CanvasRevisionForm(expected_revision=2))
    moved = await service.change(
        owner_id,
        canvas_id,
        CanvasPatchForm(expected_revision=restored.canvas.revision, shelf_id=general),
    )
    assert moved.document_revision == 0 and moved.canvas.shelf_id == general
    await shelves.delete(
        owner_id,
        source.shelf.id,
        PolicyChangeForm(expected_revision=board_revision, reason="빈 분류 삭제"),
    )
    current = await shelves.list(owner_id, board_id, manage=True)
    racing = await shelves.create(
        owner_id,
        board_id,
        ShelfCreateForm(
            expected_revision=current.board_revision,
            reason="삭제 경쟁",
            name="경쟁 분류",
            slug="canvas-create-race",
        ),
    )
    results = await asyncio.gather(
        service.create(
            owner_id, board_id, CanvasCreateForm(shelf_id=racing.shelf.id, title="삭제와 생성 경쟁")
        ),
        shelves.delete(
            owner_id,
            racing.shelf.id,
            PolicyChangeForm(expected_revision=racing.board_revision, reason="생성과 삭제 경쟁"),
        ),
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert any(
        (
            isinstance(item, ShelfException)
            and item.code.error == ShelfErrorCode.NOT_EMPTY.code.error
        )
        or (
            isinstance(item, CanvasException)
            and item.code.error == CanvasErrorCode.INVALID_SHELF.code.error
        )
        for item in results
    )
    # A separate author exercises privilege revocation and User -> Canvas SET NULL races.
    async with test_db() as db:
        author = User(
            email="pg-canvas-author@example.com",
            name="Canvas author",
            role="user",
            is_active=True,
            is_verified=True,
        )
        db.add(author)
        await db.flush()
        author_id = author.id
        grade_id = await db.scalar(
            select(BoardMemberGrade.id)
            .where(BoardMemberGrade.board_id == board_id)
            .order_by(BoardMemberGrade.rank.desc())
            .limit(1)
        )
        db.add(
            BoardMember(
                board_id=board_id,
                user_id=author_id,
                grade_id=grade_id,
                role="member",
                status="active",
            )
        )
        await db.commit()
    author_canvas = await service.create(
        author_id, board_id, CanvasCreateForm(shelf_id=general, title="작성자 초안")
    )
    policy = await shelves.shelf_policies(owner_id, general)
    actions = replace(
        policy.actions,
        create_canvas=ActionPolicy(audience="members", staff_only=True, staff_bypass=False),
    )
    results = await asyncio.gather(
        service.change(
            author_id,
            author_canvas.canvas.id,
            CanvasPatchForm(expected_revision=0, title="정책 변경과 편집 경쟁"),
        ),
        shelves.set_shelf_policies(
            owner_id,
            general,
            ShelfPoliciesForm(
                expected_revision=policy.board_revision, reason="작성 권한 회수", actions=actions
            ),
        ),
        return_exceptions=True,
    )
    assert not isinstance(results[1], Exception)
    assert not isinstance(results[0], Exception) or (
        isinstance(results[0], CanvasException)
        and results[0].code.error == CanvasErrorCode.FORBIDDEN.code.error
    )
    own = await service.get(author_id, author_canvas.canvas.id)
    with pytest.raises(CanvasException) as denied:
        await service.change(
            author_id,
            author_canvas.canvas.id,
            CanvasPatchForm(expected_revision=own.canvas.revision, title="회수 뒤 수정"),
        )
    assert denied.value.code.error == CanvasErrorCode.FORBIDDEN.code.error
    policy = await shelves.shelf_policies(owner_id, general)
    await shelves.set_shelf_policies(
        owner_id,
        general,
        ShelfPoliciesForm(
            expected_revision=policy.board_revision,
            reason="계정 경쟁 준비",
            actions=ShelfPolicyActions(**{a: None for a in ACTIONS}),
        ),
    )
    results = await asyncio.gather(
        service.create(
            author_id, board_id, CanvasCreateForm(shelf_id=general, title="계정 삭제와 생성 경쟁")
        ),
        delete_account(author_id, "pg-canvas-author@example.com"),
        return_exceptions=True,
    )
    assert not isinstance(results[1], Exception)
    if isinstance(results[0], Exception):
        assert (
            isinstance(results[0], CanvasException)
            and results[0].code.error == CanvasErrorCode.FORBIDDEN.code.error
        ) or (
            isinstance(results[0], AuthException)
            and results[0].code.error == AuthErrorCode.USER_NOT_FOUND.code.error
        )
    async with test_db() as db:
        assert await db.get(User, author_id) is None
        assert (await db.get(Canvas, author_canvas.canvas.id)).author_id is None
        assert await db.get(CanvasDocument, author_canvas.canvas.id) is not None
        assert (
            await db.scalar(
                select(func.count()).select_from(Canvas).where(Canvas.author_id == author_id)
            )
            == 0
        )


async def assert_board_lifecycle(test_db, owner_id, board_id, target_id):
    service = BoardModuleImpl(BoardPermissions(), BoardRepository(test_db))
    before = await service.home(owner_id, board_id=board_id)
    form = BoardOwnershipTransferForm(
        expected_revision=before.board.revision, target_user_id=target_id, reason="PG 소유권 위임"
    )
    with patch(
        "sqlalchemy.ext.asyncio.AsyncSession.commit", side_effect=SQLAlchemyError("commit failed")
    ):
        with pytest.raises(BoardException) as rejected:
            await service.transfer_ownership(owner_id, board_id, form)
        assert rejected.value.code.error == BoardErrorCode.UNAVAILABLE.code.error
    assert await service.home(owner_id, board_id=board_id) == before
    results = await asyncio.gather(
        service.transfer_ownership(owner_id, board_id, form),
        service.transfer_ownership(owner_id, board_id, form),
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert (
        sum(
            isinstance(item, BoardException)
            and item.code.error == BoardErrorCode.FORBIDDEN.code.error
            for item in results
        )
        == 1
    )
    result = next(item for item in results if not isinstance(item, Exception))
    assert result.owner_id == target_id and result.board_revision == before.board.revision + 1
    async with test_db() as db:
        assert (await db.get(BoardMember, (board_id, owner_id))).role == "admin"
        assert (await db.get(BoardMember, (board_id, target_id))).role == "owner"
        assert (
            await db.scalar(
                select(func.count())
                .select_from(BoardMember)
                .where(BoardMember.board_id == board_id, BoardMember.role == "owner")
            )
            == 1
        )
        assert (
            await db.scalar(
                select(func.count())
                .select_from(BoardMemberAudit)
                .where(
                    BoardMemberAudit.board_id == board_id,
                    BoardMemberAudit.action == "ownership_transferred",
                )
            )
            == 1
        )
        target_email = (await db.get(User, target_id)).email
        with pytest.raises(IntegrityError):
            await db.execute(
                text(
                    "UPDATE board_members SET role='owner' WHERE board_id=:board AND user_id=:user"
                ),
                {"board": board_id, "user": owner_id},
            )
        await db.rollback()
    with pytest.raises(BoardOwnershipRequired) as protected:
        await delete_account(target_id, target_email)
    assert protected.value.code == "BOARD_OWNERSHIP_REQUIRED"
    archived = await service.update(
        target_id,
        board_id,
        BoardSettingsPatchForm(
            expected_revision=result.board_revision, reason="PG 보관", status="archived"
        ),
    )
    delete_form = BoardDeleteForm(
        expected_revision=archived.board_revision, confirm_slug=archived.board.slug
    )
    with pytest.raises(BoardException) as forbidden:
        await service.delete_board(owner_id, board_id, delete_form)
    assert forbidden.value.code.error == BoardErrorCode.FORBIDDEN.code.error
    saved = await service.home(target_id, board_id=board_id)
    with patch(
        "sqlalchemy.ext.asyncio.AsyncSession.commit", side_effect=SQLAlchemyError("commit failed")
    ):
        with pytest.raises(BoardException) as rejected:
            await service.delete_board(target_id, board_id, delete_form)
        assert rejected.value.code.error == BoardErrorCode.UNAVAILABLE.code.error
    assert await service.home(target_id, board_id=board_id) == saved
    await service.delete_board(target_id, board_id, delete_form)
    async with test_db() as db:
        assert await db.scalar(select(func.count()).select_from(Canvas)) == 0
        assert await db.scalar(select(func.count()).select_from(CanvasDocument)) == 0
        assert await db.get(Board, board_id) is None
        assert (
            await db.scalar(
                select(func.count())
                .select_from(BoardMember)
                .where(BoardMember.board_id == board_id)
            )
            == 0
        )
        assert await db.get(User, target_id) is not None


async def assert_canvas_assets(test_db, owner_id, root):
    """Real FK checks and locks fence references, concurrent workers and late upload completion."""
    async with test_db() as db:
        owner = User(
            email="pg-assets-owner@example.com",
            name="에셋 소유자",
            role="user",
            is_active=True,
            is_verified=True,
        )
        db.add(owner)
        await db.commit()
        owner_id = owner.id
    board_service = BoardModuleImpl(BoardPermissions(), BoardRepository(test_db))
    board = await board_service.create(
        owner_id, BoardCreateForm(name="에셋 경쟁", slug="asset-races", interest_ids=["ai"])
    )
    home = await board_service.home(owner_id, board_id=board.id)
    shelf = next(s.id for s in home.shelves if s.is_default)
    access, repository = CanvasAccess(BoardPermissions()), AssetRepository(test_db)
    canvas_service = CanvasModuleImpl(access, CanvasRepository(test_db))
    canvas = (
        await canvas_service.create(
            owner_id, board.id, CanvasCreateForm(shelf_id=shelf, title="에셋")
        )
    ).canvas
    other = (
        await canvas_service.create(
            owner_id, board.id, CanvasCreateForm(shelf_id=shelf, title="다른 문서")
        )
    ).canvas
    storage = LocalObjectStorage(root, 8 * 1024 * 1024)
    await storage.initialize()
    location = StorageLocation("a" * 64, {"provider": "local", "root": str(root)})
    service = AssetModuleImpl(
        access, repository, PrivateImageStorage(storage, location), WebPImageEncoder()
    )
    cleanup = AssetCleanupModuleImpl(repository, CleanupStorage(storage, location))

    async def chunks():
        yield encoded_image()

    async def refs(ids):
        async with repository.transaction() as tx:
            _, _, current = await access.context(tx.context, owner_id, canvas.id, write=True)
            await tx.replace_refs(current, set(ids), scope="draft")

    async def age():
        async with test_db() as db:
            await db.execute(
                text("UPDATE asset_deletion_outbox SET available_at=:past"),
                {"past": datetime.now(UTC) - timedelta(seconds=1)},
            )
            await db.execute(
                text("UPDATE assets SET upload_deadline=:past"),
                {"past": datetime.now(UTC) - timedelta(seconds=1)},
            )
            await db.commit()

    try:
        image = await service.upload(owner_id, canvas.id, chunks())
        await refs([image.id])
        async with test_db() as db:
            assert (
                await db.scalar(
                    text("SELECT pg_typeof(storage_location)::text FROM assets LIMIT 1")
                )
                == "jsonb"
            )
            with pytest.raises(IntegrityError):
                await db.execute(
                    text("UPDATE assets SET state='deleting' WHERE id=:id"), {"id": image.id}
                )
            await db.rollback()
            with pytest.raises(IntegrityError):
                db.add(
                    CanvasAssetRef(
                        canvas_id=other.id, board_id=board.id, asset_id=image.id, scope="draft"
                    )
                )
                await db.commit()
            await db.rollback()
        await refs([])
        await age()
        async with test_db() as db:
            job_id = await db.scalar(
                select(AssetDeletionOutbox.id).where(AssetDeletionOutbox.asset_id == image.id)
            )
        # A document attachment and a cleanup claim serialize on the same Board/Asset locks.
        raced = await asyncio.gather(
            refs([image.id]), repository.claim(job_id, location.fingerprint), return_exceptions=True
        )
        assert not any(isinstance(item, SQLAlchemyError) for item in raced)
        claim = raced[1]
        if claim is not None:
            assert isinstance(raced[0], AssetException)
            await storage.delete(claim.object_key)
            assert await repository.finish(claim)
        else:
            assert raced[0] is None
            await refs([])
            await age()
            claims = await asyncio.gather(
                repository.claim(job_id, location.fingerprint),
                repository.claim(job_id, location.fingerprint),
            )
            assert sum(item is not None for item in claims) == 1
            claim = next(item for item in claims if item is not None)
            await age()
            successor = await repository.claim(job_id, location.fingerprint)
            assert successor and successor.token != claim.token
            assert not await repository.finish(claim)
            await storage.delete(successor.object_key)
            assert await repository.finish(successor)
        # Hold file I/O open while the Board is archived/deleted. SQL locks must be released.
        started, release = asyncio.Event(), asyncio.Event()
        original_put = storage.put

        async def slow_put(key, data, content_type):
            started.set()
            await release.wait()
            return await original_put(key, data, content_type)

        with patch.object(storage, "put", side_effect=slow_put):
            uploading = asyncio.create_task(service.upload(owner_id, canvas.id, chunks()))
            await asyncio.wait_for(started.wait(), timeout=5)
            try:
                current = await board_service.home(owner_id, board_id=board.id)
                archived = await asyncio.wait_for(
                    board_service.update(
                        owner_id,
                        board.id,
                        BoardSettingsPatchForm(
                            expected_revision=current.board.revision,
                            reason="업로드 중 종료",
                            status="archived",
                        ),
                    ),
                    timeout=5,
                )
                await asyncio.wait_for(
                    board_service.delete_board(
                        owner_id,
                        board.id,
                        BoardDeleteForm(
                            expected_revision=archived.board_revision, confirm_slug=board.slug
                        ),
                    ),
                    timeout=5,
                )
            finally:
                release.set()
            with pytest.raises(CanvasException):
                await uploading
        async with test_db() as db:
            assert await db.get(Board, board.id) is None
            assert (
                await db.scalar(
                    select(func.count()).select_from(Asset).where(Asset.board_id == board.id)
                )
                == 0
            )
            late = await db.scalar(
                select(AssetDeletionOutbox).where(AssetDeletionOutbox.state == "pending")
            )
            assert late and late.reason == "upload_failed"
        await age()
        assert (await cleanup.drain())["done"] == 1
        async with test_db() as db:
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(AssetDeletionOutbox)
                    .where(AssetDeletionOutbox.state != "done")
                )
                == 0
            )
    finally:
        await storage.close()


def test_real_migration_creation_race_and_downgrade(monkeypatch, tmp_path):
    url = make_url(database_config.DATABASE_URL)
    assert url.drivername == "postgresql+asyncpg" and url.host in {"localhost", "127.0.0.1", "::1"}
    schema = "canvanity_creation_test_" + uuid4().hex
    config = _build_alembic_config(database_config.DATABASE_URL)

    async def run():
        admin = create_async_engine(database_config.DATABASE_URL)
        engine = create_async_engine(
            database_config.DATABASE_URL, connect_args={"server_settings": {"search_path": schema}}
        )
        created = False

        async def migrate(target, downgrade=False):
            async with engine.begin() as connection:

                def apply(sync_connection):
                    config.attributes["connection"] = sync_connection
                    (command.downgrade if downgrade else command.upgrade)(config, target)

                await connection.run_sync(apply)

        @asynccontextmanager
        async def test_db():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                yield db

        monkeypatch.setattr("app.infrastructure.database.provider.transactions._session", test_db)
        try:
            async with admin.begin() as connection:
                await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                created = True
            await migrate("head")
            async with test_db() as db:
                user = User(
                    email="pg-board@example.com",
                    name="Board owner",
                    role="user",
                    is_active=True,
                    is_verified=True,
                )
                db.add(user)
                await db.commit()
                user_id = user.id
            service = BoardModuleImpl(BoardPermissions(), BoardRepository(test_db))
            form = BoardCreateForm(name="PG 보드", slug="same-address", interest_ids=["ai"])
            results = await asyncio.gather(
                service.create(user_id, form), service.create(user_id, form), return_exceptions=True
            )
            assert sum(not isinstance(result, Exception) for result in results) == 1
            failures = [result for result in results if isinstance(result, BoardException)]
            assert (
                len(failures) == 1
                and failures[0].code.error == BoardErrorCode.SLUG_TAKEN.code.error
            )
            board = next(result for result in results if not isinstance(result, Exception))
            home = await service.home(user_id, board_id=board.id)
            assert len(home.shelves) == 2 and home.membership.grade_name == "뉴커머"
            other = await service.create(user_id, BoardCreateForm(name="Other", slug="other-board"))
            async with test_db() as db:
                assert (
                    await db.scalar(
                        text("SELECT pg_typeof(document)::text FROM board_layouts LIMIT 1")
                    )
                    == "jsonb"
                )
                other_grade = await db.scalar(
                    select(BoardMemberGrade.id)
                    .where(BoardMemberGrade.board_id == other.id)
                    .limit(1)
                )
                with pytest.raises(IntegrityError):
                    await db.execute(
                        text("UPDATE board_members SET grade_id=:grade WHERE board_id=:board"),
                        {"grade": other_grade, "board": board.id},
                    )
                await db.rollback()
            # At 19 owned boards, two different concurrent creations must not exceed the limit.
            for index in range(17):
                await service.create(
                    user_id, BoardCreateForm(name=f"Quota {index}", slug=f"quota-{index}")
                )
            results = await asyncio.gather(
                *[
                    service.create(user_id, BoardCreateForm(name="Last", slug=f"last-{i}"))
                    for i in range(2)
                ],
                return_exceptions=True,
            )
            assert sum(not isinstance(result, Exception) for result in results) == 1
            assert any(
                isinstance(result, BoardException)
                and result.code.error == BoardErrorCode.LIMIT_REACHED.code.error
                for result in results
            )
            async with test_db() as db:
                assert await db.scalar(select(func.count()).select_from(Board)) == 20
            async with test_db() as db:
                newcomer = User(
                    email="pg-join@example.com",
                    name="Joiner",
                    role="user",
                    is_active=True,
                    is_verified=True,
                )
                db.add(newcomer)
                await db.commit()
                newcomer_id = newcomer.id
            membership = BoardMembershipModuleImpl(BoardPermissions(), BoardRepository(test_db))
            joined = await asyncio.gather(
                membership.join(newcomer_id, board.id), membership.join(newcomer_id, board.id)
            )
            assert joined[0] == joined[1] and joined[0].role == "member"
            async with test_db() as db:
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(BoardMemberAudit)
                        .where(
                            BoardMemberAudit.board_id == board.id,
                            BoardMemberAudit.action == "member_joined",
                        )
                    )
                    == 1
                )
                assert (await db.get(Board, board.id)).revision == 1
            updates = await asyncio.gather(
                membership.change_member(
                    user_id,
                    board.id,
                    newcomer_id,
                    BoardMemberPatchForm(
                        expected_revision=1, reason="동시 제재", status="suspended"
                    ),
                ),
                membership.change_member(
                    user_id,
                    board.id,
                    newcomer_id,
                    BoardMemberPatchForm(expected_revision=1, reason="동시 역할", role="moderator"),
                ),
                return_exceptions=True,
            )
            assert sum(not isinstance(item, Exception) for item in updates) == 1
            assert (
                sum(
                    isinstance(item, BoardException)
                    and item.code.error == BoardErrorCode.CONFLICT.code.error
                    for item in updates
                )
                == 1
            )
            async with test_db() as db:
                assert (await db.get(Board, board.id)).revision == 2
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(BoardMemberAudit)
                        .where(
                            BoardMemberAudit.board_id == board.id,
                            BoardMemberAudit.action == "member_updated",
                        )
                    )
                    == 1
                )
                assert (
                    await db.scalar(
                        text(
                            "SELECT count(*) FROM pg_indexes WHERE schemaname=:schema AND indexname IN ('ix_board_members_page','ix_board_member_audit_page')"
                        ),
                        {"schema": schema},
                    )
                    == 2
                )
            restored = await membership.change_member(
                user_id,
                board.id,
                newcomer_id,
                BoardMemberPatchForm(
                    expected_revision=2, reason="복원", role="member", status="active"
                ),
            )
            assert restored.board_revision == 3
            with pytest.raises(BoardException) as rejected:
                await membership.change_member(
                    user_id,
                    board.id,
                    newcomer_id,
                    BoardMemberPatchForm(
                        expected_revision=3,
                        reason="다른 보드 등급",
                        grade_id=other_grade,
                        status="banned",
                    ),
                )
            assert rejected.value.code.error == BoardErrorCode.INVALID_GRADE.code.error
            async with test_db() as db:
                assert (await db.get(BoardMember, (board.id, newcomer_id))).status == "active"
                assert (await db.get(Board, board.id)).revision == 3
            await assert_grade_management(test_db, user_id, board.id)
            await assert_member_invitations(test_db, user_id, board.id)
            await assert_board_settings(test_db, user_id, board.id, newcomer_id)
            await assert_shelf_management(test_db, user_id, board.id, other.id, other_grade)
            await assert_canvas_drafts(test_db, user_id, board.id, other.id, other_grade)
            await assert_canvas_assets(test_db, user_id, tmp_path / "pg-assets")
            await assert_board_lifecycle(test_db, user_id, board.id, newcomer_id)
            await service.delete_board(
                user_id,
                other.id,
                BoardDeleteForm(expected_revision=0, confirm_slug=other.slug),
            )
            async with test_db() as db:
                assert await db.get(BoardLayout, board.id) is None
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(BoardMember)
                        .where(BoardMember.board_id == board.id)
                    )
                    == 0
                )
            await migrate("0023_broaden_interest_catalog", downgrade=True)
            async with test_db() as db:
                assert await db.scalar(text("SELECT to_regclass('boards')")) is None
                assert (
                    await db.scalar(select(User.email).where(User.id == user_id))
                    == "pg-board@example.com"
                )
            await migrate("head")
            async with test_db() as db:
                assert await db.scalar(select(func.count()).select_from(Board)) == 0
        finally:
            await engine.dispose()
            if created:
                async with admin.begin() as connection:
                    await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
                    assert (
                        await connection.scalar(
                            text("SELECT count(*) FROM pg_namespace WHERE nspname=:schema"),
                            {"schema": schema},
                        )
                        == 0
                    )
            await admin.dispose()

    asyncio.run(run())
