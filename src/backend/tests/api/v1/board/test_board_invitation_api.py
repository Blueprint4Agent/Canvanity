from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.common.domain.community.board import BoardMemberDetail, BoardMemberUpdateResponse
from app.http.dependencies.authentication import get_current_session_user
from app.http.exception_handlers import register_exception_handlers
from app.modules.community.board_membership.interface import BoardMembershipModule
from app.routers.v1.router import board_router as router

pytestmark = pytest.mark.api_test
PATH = "/api/v1/boards/00000000-0000-0000-0000-000000000001/members"


@pytest.fixture
def invitation_api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    module = mock_module(BoardMembershipModule)
    return TestClient(app), module


def test_invitation_requires_bearer_authentication():
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    response = TestClient(app).post(
        PATH, json={"user_id": 2, "expected_revision": 0, "reason": "등록"}
    )
    assert response.status_code == 401


def test_invitation_route_uses_member_detail_contract(invitation_api):
    client, module = invitation_api
    module.invite.return_value = BoardMemberUpdateResponse(
        member=BoardMemberDetail(
            user_id=2,
            name="초대 회원",
            handle=None,
            role="member",
            status="active",
            grade_id=UUID("00000000-0000-0000-0000-000000000002"),
            grade_name="뉴커머",
            grade_rank=0,
            joined_at=datetime(2026, 10, 28, tzinfo=UTC),
        ),
        board_revision=1,
    )
    response = client.post(
        PATH, json={"user_id": 2, "expected_revision": 0, "reason": "  수동 등록  "}
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json() == TypeAdapter(BoardMemberUpdateResponse).dump_python(
        module.invite.return_value, mode="json"
    )
    module.invite.assert_awaited_once()
    assert module.invite.call_args.args[2].reason == "수동 등록"


@pytest.mark.parametrize(
    "changes",
    [
        {"user_id": 0},
        {"user_id": -1},
        {"user_id": 2**31},
        {"user_id": True},
        {"user_id": 1.5},
        {"user_id": "2"},
        {"user_id": None},
        {"expected_revision": -1},
        {"reason": " "},
        {"reason": "a" * 501},
        {"role": "admin"},
        {"status": "active"},
        {"grade_id": "00000000-0000-0000-0000-000000000002"},
        {"email": "invite@example.com"},
    ],
)
def test_invitation_rejects_unsupported_fields_and_invalid_input(invitation_api, changes):
    client, module = invitation_api
    response = client.post(
        PATH, json={"user_id": 2, "expected_revision": 0, "reason": "등록", **changes}
    )
    assert response.status_code == 422
    module.invite.assert_not_awaited()
