from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import get_current_session_user, get_current_token_user
from app.http.exception_handlers import register_exception_handlers
from app.modules.community.board_grade.interface import (
    BoardGradeModule,
    BoardGradeResult,
    BoardGradesResult,
)
from app.modules.community.common.exceptions import BoardException
from app.routers.v1.board.grades import BoardGradePatchForm
from app.routers.v1.router import board_router as router

pytestmark = pytest.mark.api_test
BOARD = UUID("00000000-0000-0000-0000-000000000001")
GRADE = "00000000-0000-0000-0000-000000000002"
PATH = f"/api/v1/boards/{BOARD}/grades"
GRADE_DATA = {"id": GRADE, "name": "뉴커머", "rank": 0, "is_default": True}


@pytest.fixture
def grade_api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    app.dependency_overrides[get_current_token_user] = lambda: None
    module = mock_module(BoardGradeModule)
    return TestClient(app), module


@pytest.mark.parametrize(
    "method,suffix,body,operation,expected",
    [
        ("GET", "", None, "list", 200),
        ("POST", "", {"name": "뉴커머", "rank": 0}, "create", 201),
        ("PATCH", "/order", {"grade_ids": [GRADE]}, "reorder", 200),
        ("PATCH", f"/{GRADE}", {"is_default": True}, "change", 200),
        ("DELETE", f"/{GRADE}", {"replacement_grade_id": GRADE}, "delete", 200),
    ],
)
def test_grade_router_contract(grade_api, method, suffix, body, operation, expected):
    client, module = grade_api
    data = {"board_revision": 4}
    data["grade" if operation in {"create", "change"} else "items"] = (
        GRADE_DATA if operation in {"create", "change"} else [GRADE_DATA]
    )
    getattr(module, operation).return_value = (
        TypeAdapter(BoardGradeResult).validate_python(data)
        if operation in {"create", "change"}
        else TypeAdapter(BoardGradesResult).validate_python(data)
    )
    payload = {"expected_revision": 3, "reason": "등급 설정", **body} if body else None
    response = client.request(method, PATH + suffix, json=payload)
    assert response.status_code == expected, response.text
    assert response.json() == data
    assert response.headers["cache-control"] == "private, no-store"
    if expected == 201:
        assert response.headers["location"] == PATH + f"/{GRADE}"
    getattr(module, operation).assert_awaited_once()


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"name": None},
        {"is_default": None},
        {"is_default": False},
        {"name": "  "},
        {"name": "a" * 31},
        {"rank": 30},
        {"owner_id": 1},
        {"name": "Valid", "reason": " "},
    ],
)
def test_grade_patch_rejects_invalid_input_before_module(grade_api, changes):
    client, module = grade_api
    response = client.patch(
        PATH + f"/{GRADE}", json={"expected_revision": 3, "reason": "설정", **changes}
    )
    assert response.status_code == 422
    module.change.assert_not_awaited()


@pytest.mark.parametrize("rank", [-1, 2**31, 1.5, True])
def test_grade_rank_respects_database_integer_range(grade_api, rank):
    client, module = grade_api
    response = client.post(
        PATH, json={"expected_revision": 3, "reason": "추가", "name": "새 등급", "rank": rank}
    )
    assert response.status_code == 422
    module.create.assert_not_awaited()


def test_grade_patch_schema_and_error_message_follow_contract(grade_api):
    schema = BoardGradePatchForm.model_json_schema()
    assert schema["required"] == ["expected_revision", "reason"]
    assert [v["required"] for v in schema["allOf"][0]["anyOf"]] == [["name"], ["is_default"]]
    assert schema["properties"]["name"]["type"] == "string"
    assert schema["properties"]["is_default"]["const"] is True
    assert all("default" not in schema["properties"][field] for field in ("name", "is_default"))
    client, module = grade_api
    module.list.side_effect = BoardException(BoardErrorCode.NOT_FOUND)
    response = client.get(PATH, headers={"Accept-Language": "ko"})
    assert response.status_code == 404
    assert response.json()["detail"] == {"error": "BOARD_NOT_FOUND", "message": "Board not found."}
