from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.common.domain.community.board import (
    BOARD_SETTING_FIELDS,
    BoardSummary,
    BoardUpdateResponse,
)
from app.http.dependencies.authentication import get_current_session_user
from app.http.exception_handlers import register_exception_handlers
from app.modules.community.board.interface import BoardModule
from app.routers.common.board import BoardSettingsPatchForm
from app.routers.v1.router import board_router as router

pytestmark = pytest.mark.api_test
PATH = "/api/v1/boards/00000000-0000-0000-0000-000000000001"


@pytest.fixture
def settings_api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    module = mock_module(BoardModule)
    return TestClient(app), module


def test_settings_requires_bearer():
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    assert (
        TestClient(app)
        .patch(PATH, json={"expected_revision": 0, "reason": "설정", "name": "보드"})
        .status_code
        == 401
    )


def test_settings_route_response_and_patch_contract(settings_api):
    client, module = settings_api
    module.update.return_value = BoardUpdateResponse(
        board=BoardSummary(
            id=UUID(PATH.rsplit("/", 1)[1]),
            owner_id=1,
            slug="board-settings",
            name="보드",
            description="",
            visibility="public",
            join_policy="open",
            status="active",
            revision=1,
            interest_ids=[],
            created_at=datetime(2026, 10, 28, tzinfo=UTC),
        ),
        rules="규칙",
        board_revision=1,
    )
    response = client.patch(
        PATH, json={"expected_revision": 0, "reason": "  관리  ", "rules": "규칙"}
    )
    assert response.status_code == 200, response.text
    assert response.json() == TypeAdapter(BoardUpdateResponse).dump_python(
        module.update.return_value, mode="json"
    )
    assert response.headers["cache-control"] == "private, no-store"
    assert module.update.call_args.args[2].reason == "관리"
    assert module.update.call_args.args[2].fields_set == {"rules"}
    schema = BoardSettingsPatchForm.model_json_schema()
    assert schema["required"] == ["expected_revision", "reason"]
    assert [variant["required"] for variant in schema["allOf"][0]["anyOf"]] == [
        [field] for field in BOARD_SETTING_FIELDS
    ]
    for field in BOARD_SETTING_FIELDS:
        assert (
            "default" not in schema["properties"][field]
            and "anyOf" not in schema["properties"][field]
        )


@pytest.mark.parametrize(
    "changes",
    [
        {},
        *[{field: None} for field in BOARD_SETTING_FIELDS],
        {"name": " "},
        {"name": "a" * 81},
        {"description": "a" * 2001},
        {"rules": "a" * 10001},
        {"interest_ids": ["ai", "ai"]},
        {"interest_ids": ["a", "b", "c", "d"]},
        {"interest_ids": ["a" * 41]},
        {"interest_ids": [""]},
        {"status": "suspended"},
        {"join_policy": "approval"},
        {"visibility": "hidden"},
        {"slug": "new-slug"},
        {"owner_id": 2},
        {"avatar_asset_id": "00000000-0000-0000-0000-000000000002"},
        {"reason": " ", "name": "보드"},
        {"expected_revision": -1, "name": "보드"},
    ],
)
def test_invalid_settings_do_not_reach_module(settings_api, changes):
    client, module = settings_api
    response = client.patch(PATH, json={"expected_revision": 0, "reason": "설정", **changes})
    assert response.status_code == 422, response.text
    module.update.assert_not_awaited()
