import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.http.dependencies.authentication import get_current_session_user
from app.http.exception_handlers import register_exception_handlers
from app.modules.community.board.interface import BoardModule
from app.routers.v1.router import board_router as router

pytestmark = pytest.mark.api_test


def test_creation_rejects_unauthenticated_requests():
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    assert (
        TestClient(app)
        .post("/api/v1/boards", json={"name": "Board", "slug": "test-board"})
        .status_code
        == 401
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "   "},
        {"slug": "UPPER"},
        {"slug": "new"},
        {"interest_ids": ["ai"] * 2},
        {"interest_ids": ["a", "b", "c", "d"]},
        {"visibility": "private", "join_policy": "open"},
        {"owner_id": 999},
    ],
)
def test_creation_validates_public_contract_before_module(changes, sample_user, mock_module):
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    module = mock_module(BoardModule)
    response = TestClient(app).post(
        "/api/v1/boards", json={"name": "Board", "slug": "test-board", **changes}
    )
    assert response.status_code == 422
    module.create.assert_not_called()


def test_member_patch_schema_matches_omission_and_null_rules():
    from app.routers.v1.board.members import BoardMemberPatchForm

    schema = BoardMemberPatchForm.model_json_schema()
    assert set(schema["required"]) == {"expected_revision", "reason"}
    variants = schema["allOf"][0]["anyOf"]
    assert [item["required"] for item in variants] == [
        [name] for name in ("role", "status", "grade_id")
    ]
    assert all(item["properties"][item["required"][0]]["type"] == "string" for item in variants)
    for name in ("role", "status", "grade_id"):
        property_schema = schema["properties"][name]
        assert property_schema["type"] == "string"
        assert "default" not in property_schema and "anyOf" not in property_schema
