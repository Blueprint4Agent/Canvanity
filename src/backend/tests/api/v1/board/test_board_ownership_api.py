from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.common.domain.community.board import BoardOwnershipTransferResponse
from app.http.dependencies.authentication import get_current_session_user
from app.http.exception_handlers import register_exception_handlers
from app.modules.community.board.interface import BoardModule
from app.routers.v1.router import board_router as router

pytestmark = pytest.mark.api_test
PATH = "/api/v1/boards/00000000-0000-0000-0000-000000000001/ownership-transfer"


@pytest.fixture
def ownership_api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    module = mock_module(BoardModule)
    return TestClient(app), module


def test_ownership_requires_bearer():
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    assert (
        TestClient(app)
        .post(PATH, json={"expected_revision": 0, "target_user_id": 2, "reason": "위임"})
        .status_code
        == 401
    )


def test_ownership_route_returns_explicit_receipt(ownership_api):
    client, module = ownership_api
    module.transfer_ownership.return_value = BoardOwnershipTransferResponse(
        board_id=UUID(PATH.split("/")[-2]),
        previous_owner_id=1,
        owner_id=2,
        board_revision=1,
    )
    response = client.post(
        PATH, json={"expected_revision": 0, "target_user_id": 2, "reason": "  위임  "}
    )
    assert response.status_code == 200
    assert response.json() == TypeAdapter(BoardOwnershipTransferResponse).dump_python(
        module.transfer_ownership.return_value, mode="json"
    )
    assert response.headers["cache-control"] == "private, no-store"
    assert module.transfer_ownership.call_args.args[2].reason == "위임"


@pytest.mark.parametrize(
    "changes",
    [
        {"target_user_id": 0},
        {"target_user_id": -1},
        {"target_user_id": 2**31},
        {"target_user_id": True},
        {"target_user_id": "2"},
        {"target_user_id": None},
        {"expected_revision": -1},
        {"reason": " "},
        {"reason": "a" * 501},
        {"role": "owner"},
        {"owner_id": 2},
        {"status": "active"},
    ],
)
def test_invalid_ownership_input_never_reaches_module(ownership_api, changes):
    client, module = ownership_api
    response = client.post(
        PATH, json={"expected_revision": 0, "target_user_id": 2, "reason": "위임", **changes}
    )
    assert response.status_code == 422
    module.transfer_ownership.assert_not_awaited()
