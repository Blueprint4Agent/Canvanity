"""Audit authentication mechanisms separately from feature and role authorization."""

import asyncio

import pytest

from app.cli.manage_user_role import change_role
from app.routers.common.types import UserRole
from tests.fixtures.payload_data import build_login_payload, build_signup_payload

pytestmark = pytest.mark.primary_data

SESSION_ONLY = [
    ("GET", "/api/v1/me/canvases", None),
    ("GET", "/api/v1/me/subscriptions/canvases", None),
    ("POST", "/api/v1/tags", {"name": "session-only-tag"}),
    ("POST", "/api/v1/auth/me/password/code/verify", {"code": "123456"}),
    ("POST", "/api/v1/auth/me/deletion-code/verify", {"code": "123456"}),
    ("POST", "/api/v1/auth/me/password/code", None),
    ("POST", "/api/v1/auth/me/password", {"code": "123456", "password": "NewPassword123!"}),
    ("POST", "/api/v1/auth/me/deletion-code", None),
    ("DELETE", "/api/v1/auth/me", {"email": "tester@example.com", "code": "123456"}),
]
ADMIN_PATHS = ["/api/v1/auth/admin/users", "/api/v1/auth/admin/user-role-stats"]


@pytest.fixture
def credentials(integration_client):
    client = integration_client
    assert client.post("/api/v1/auth/signup", json=build_signup_payload()).status_code == 200
    result = client.post("/api/v1/auth/login", json=build_login_payload())
    assert result.status_code == 200
    bearer = {"Authorization": f"Bearer {result.json()['access_token']}"}
    key = client.post("/api/v1/api-keys", json={"name": "policy-audit"}, headers=bearer)
    assert key.status_code == 200
    return bearer, {"X-API-Key": key.json()["api_key"]}, result.json()["user"]["id"]


@pytest.mark.parametrize("method,path,body", SESSION_ONLY)
def test_issued_api_key_cannot_substitute_for_session(
    integration_client, credentials, method, path, body
):
    """Scenario: all session-only operations reject a real otherwise-valid API key."""
    # Given: a genuine key that authenticates the general user endpoint.
    bearer, key, _ = credentials
    assert integration_client.get("/api/v1/auth/me", headers=key).status_code == 200
    # When: the key is used on a session-only route.
    rejected = integration_client.request(method, path, json=body, headers=key)
    # Then: the key is rejected for authentication, while bearer gets past that guard.
    assert rejected.status_code == 401
    assert rejected.json()["detail"]["error"] == "INVALID_TOKEN"
    accepted = integration_client.request(method, path, json=body, headers=bearer)
    assert accepted.status_code in {200, 201, 400, 403, 404, 503}
    if accepted.status_code not in {200, 201}:
        assert accepted.json()["detail"]["error"] not in {"INVALID_TOKEN", "API_KEY_INVALID"}
    template = path.replace("cs_test_fixture", "{session_id}")
    template = template.replace("pm_fixture", "{method_id}").replace("seti_fixture", "{intent_id}")
    assert integration_client.app.openapi()["paths"][template][method.lower()]["security"] == [
        {"OAuth2PasswordBearer": []}
    ]


@pytest.mark.parametrize("path", ADMIN_PATHS)
def test_admin_routes_accept_keys_but_enforce_owner_role(integration_client, credentials, path):
    """Scenario: the same key gets 403 for a user and succeeds after its owner becomes admin."""
    # Given: a valid API key owned by a regular user.
    _, key, user_id = credentials
    response = integration_client.get(path, headers=key)
    assert response.status_code == 403
    assert response.json()["detail"]["error"] == "INSUFFICIENT_ROLE"
    assert response.json()["detail"]["details"] == {
        "required_roles": ["admin", "manager"],
        "current_role": "user",
    }
    # When: the database role changes without reissuing the key.
    asyncio.run(change_role(str(build_signup_payload()["email"]), UserRole.ADMIN))
    # Then: role is read from the current owner, not embedded in the key.
    assert integration_client.get(path, headers=key).status_code == 200
    assert {"APIKeyHeader": []} in integration_client.app.openapi()["paths"][path]["get"][
        "security"
    ]


def test_general_routes_accept_api_key_and_mixed_invalid_bearer_is_rejected(
    integration_client, credentials, monkeypatch
):
    """Scenario: a key supports profile, key management, events and logout but cannot bypass bad bearer."""
    # Given: a real key; only the infinite SSE source is replaced with a finite stream.
    _, key, _ = credentials

    async def finite_stream(**kwargs):
        from app.infrastructure.realtime.events import build_realtime_event

        yield build_realtime_event("connected"), None

    monkeypatch.setattr("app.infrastructure.realtime.provider.stream_user_events", finite_stream)
    # When/Then: the ordinary operations accept API-key authentication.
    client = integration_client
    assert client.get("/api/v1/auth/me", headers=key).status_code == 200
    assert (
        client.patch("/api/v1/auth/me", headers=key, json={"name": "Audit User"}).status_code == 200
    )
    assert client.get("/api/v1/api-keys", headers=key).status_code == 200
    created = client.post("/api/v1/api-keys", headers=key, json={"name": "second-audit"})
    assert created.status_code == 200
    key_id = created.json()["key"]["id"]
    assert (
        client.patch(
            f"/api/v1/api-keys/{key_id}/status", headers=key, json={"enabled": False}
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/api-keys/{key_id}", headers=key).status_code == 200
    assert client.get("/api/v1/events/stream", headers=key).status_code == 200
    rejected = client.get("/api/v1/auth/me", headers={**key, "Authorization": "Bearer invalid"})
    assert rejected.status_code == 401
    assert client.post("/api/v1/auth/logout", headers=key).status_code == 200


def test_openapi_session_only_inventory_is_explicit(integration_client):
    """Scenario: all session-only paths are audited so new undocumented exceptions cannot hide."""
    # Given: the runtime OpenAPI used by Swagger.
    schema = integration_client.app.openapi()
    # When: only-bearer operations are collected.
    actual = {
        (method.upper(), path)
        for path, operations in schema["paths"].items()
        for method, operation in operations.items()
        if isinstance(operation, dict)
        and operation.get("security") == [{"OAuth2PasswordBearer": []}]
    }
    # Then: it exactly matches the explicit session policy exceptions.
    expected = {
        (method, path.replace("cs_test_fixture", "{session_id}"))
        for method, path, _ in SESSION_ONLY
    }
    expected |= {
        ("POST", "/api/v1/boards"),
        ("PUT", "/api/v1/boards/{board_id}/media/{slot}"),
        ("DELETE", "/api/v1/boards/{board_id}/media/{slot}"),
        ("DELETE", "/api/v1/boards/{board_id}"),
        ("PATCH", "/api/v1/boards/{board_id}"),
        ("POST", "/api/v1/boards/{board_id}/join"),
        ("GET", "/api/v1/boards/{board_id}/subscription"),
        ("PUT", "/api/v1/boards/{board_id}/subscription"),
        ("DELETE", "/api/v1/boards/{board_id}/subscription"),
        ("DELETE", "/api/v1/boards/{board_id}/membership"),
        ("GET", "/api/v1/boards/{board_id}/members"),
        ("POST", "/api/v1/boards/{board_id}/members"),
        ("POST", "/api/v1/boards/{board_id}/ownership-transfer"),
        ("PATCH", "/api/v1/boards/{board_id}/members/{user_id}"),
        ("GET", "/api/v1/boards/{board_id}/member-audit"),
        ("GET", "/api/v1/boards/{board_id}/layout"),
        ("PUT", "/api/v1/boards/{board_id}/layout"),
        ("POST", "/api/v1/boards/{board_id}/grades"),
        ("PATCH", "/api/v1/boards/{board_id}/grades/order"),
        ("PATCH", "/api/v1/boards/{board_id}/grades/{grade_id}"),
        ("DELETE", "/api/v1/boards/{board_id}/grades/{grade_id}"),
        ("POST", "/api/v1/boards/{board_id}/shelves"),
        ("PATCH", "/api/v1/boards/{board_id}/shelves/order"),
        ("PATCH", "/api/v1/shelves/{shelf_id}"),
        ("DELETE", "/api/v1/shelves/{shelf_id}"),
        ("GET", "/api/v1/boards/{board_id}/policies"),
        ("PUT", "/api/v1/boards/{board_id}/policies"),
        ("GET", "/api/v1/shelves/{shelf_id}/policies"),
        ("PUT", "/api/v1/shelves/{shelf_id}/policies"),
        ("POST", "/api/v1/boards/{board_id}/canvases"),
        ("PATCH", "/api/v1/canvases/{canvas_id}"),
        ("DELETE", "/api/v1/canvases/{canvas_id}"),
        ("PUT", "/api/v1/canvases/{canvas_id}/document"),
        ("POST", "/api/v1/canvases/{canvas_id}/restore"),
        ("POST", "/api/v1/canvases/{canvas_id}/publish"),
        ("POST", "/api/v1/canvases/{canvas_id}/unpublish"),
        ("PUT", "/api/v1/canvases/{canvas_id}/like"),
        ("PUT", "/api/v1/canvases/{canvas_id}/view"),
        ("DELETE", "/api/v1/canvases/{canvas_id}/like"),
        ("POST", "/api/v1/canvases/{canvas_id}/comments"),
        ("PATCH", "/api/v1/canvases/{canvas_id}/comments/{comment_id}"),
        ("DELETE", "/api/v1/canvases/{canvas_id}/comments/{comment_id}"),
        ("POST", "/api/v1/canvases/{canvas_id}/assets"),
        ("DELETE", "/api/v1/canvases/{canvas_id}/assets/{asset_id}"),
    }
    assert actual == expected


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", "/api/v1/billing/config", None),
        (
            "POST",
            "/api/v1/billing/setup-sessions",
            {"request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29"},
        ),
        ("GET", "/api/v1/billing/setup-sessions/cs_test_fixture", None),
        ("GET", "/api/v1/billing/payment-methods", None),
        ("GET", "/api/v1/billing/plans", None),
        ("GET", "/api/v1/billing/subscription", None),
        ("GET", "/api/v1/billing/profile", None),
        (
            "PUT",
            "/api/v1/billing/profile",
            {
                "request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29",
                "email": "invoice@example.com",
                "name": "Name",
                "address": {},
            },
        ),
        (
            "POST",
            "/api/v1/billing/payment-methods/pm_fixture",
            {"request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29", "action": "default"},
        ),
        (
            "POST",
            "/api/v1/billing/card-setups",
            {"request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29"},
        ),
        ("GET", "/api/v1/billing/card-setups/seti_fixture", None),
        ("GET", "/api/v1/billing/invoices", None),
        (
            "POST",
            "/api/v1/billing/portal-sessions",
            {"request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29"},
        ),
        (
            "POST",
            "/api/v1/billing/subscription/change",
            {
                "request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29",
                "plan": "free",
                "expected_version": "a" * 64,
            },
        ),
        ("GET", "/api/v1/billing/checkout-sessions/cs_test_fixture", None),
        (
            "POST",
            "/api/v1/billing/checkout-sessions",
            {
                "request_id": "9a3f996f-7e30-4be4-8d74-86f4d8366b29",
                "plan": "monthly",
                "currency": "krw",
            },
        ),
    ],
)
def test_billing_api_key_guards(integration_client, credentials, method, path, body):
    """Scenario: billing accepts owner keys and rejects invalid, disabled and mixed credentials."""
    # Given: an issued owner key and a second authenticated user.
    client = integration_client
    bearer, key, _ = credentials
    assert (
        client.post(
            "/api/v1/auth/signup", json=build_signup_payload(email="other@example.com")
        ).status_code
        == 200
    )
    other = client.post("/api/v1/auth/login", json=build_login_payload(email="other@example.com"))
    other_bearer = {"Authorization": f"Bearer {other.json()['access_token']}"}
    # When/Then: invalid and conflicting credentials fail before Stripe I/O.
    for headers, status_code, error in [
        ({"X-API-Key": "invalid"}, 401, "API_KEY_INVALID"),
        ({**key, "Authorization": "Bearer invalid"}, 401, "INVALID_TOKEN"),
        ({**key, **other_bearer}, 403, "API_KEY_USER_MISMATCH"),
    ]:
        response = client.request(method, path, headers=headers, json=body)
        assert response.status_code == status_code
        assert response.json()["detail"]["error"] == error
    for headers in [key, {**key, **bearer}]:
        accepted = client.request(method, path, headers=headers, json=body)
        assert accepted.status_code in {200, 503}
    keys = client.get("/api/v1/api-keys", headers=bearer).json()
    key_id = keys["items"][0]["id"]
    assert (
        client.patch(
            f"/api/v1/api-keys/{key_id}/status", headers=bearer, json={"enabled": False}
        ).status_code
        == 200
    )
    rejected = client.request(method, path, headers=key, json=body)
    assert rejected.status_code == 401
    assert rejected.json()["detail"]["error"] == "API_KEY_INVALID"
    template = path.replace("cs_test_fixture", "{session_id}")
    template = template.replace("pm_fixture", "{method_id}").replace("seti_fixture", "{intent_id}")
    operation = client.app.openapi()["paths"][template][method.lower()]
    assert operation["security"] == [{"OAuth2PasswordBearer": []}, {"APIKeyHeader": []}]
    assert "403" in operation["responses"]


def test_manager_can_read_directory_but_cannot_use_admin_routes(integration_client, credentials):
    """Scenario: both authentication methods enforce the same manager privileges."""
    # Given: credentials issued before the owner became a manager.
    bearer, key, user_id = credentials
    asyncio.run(change_role(str(build_signup_payload()["email"]), UserRole.MANAGER))
    for headers in (bearer, key):
        # When: a manager reads the directory and requests administrator operations.
        for path in ADMIN_PATHS:
            assert integration_client.get(path, headers=headers).status_code == 200
        for method, path in (
            ("GET", "/api/v1/admin/status"),
            ("GET", "/api/v1/inquiries/admin"),
            ("PATCH", "/api/v1/inquiries/1/status"),
        ):
            response = integration_client.request(method, path, headers=headers)
            # Then: the administrator guard rejects the request before resource access.
            assert response.status_code == 403
            assert response.json()["detail"]["error"] == "INSUFFICIENT_ROLE"
            assert response.json()["detail"]["details"] == {
                "required_roles": ["admin"],
                "current_role": "manager",
            }


def test_board_mutations_require_session_and_private_reads_do_not_accept_api_keys(
    integration_client, credentials
):
    bearer, key, _ = credentials
    client = integration_client
    payload = {
        "name": "Private board",
        "slug": "session-private",
        "visibility": "private",
        "join_policy": "invite",
    }
    assert client.post("/api/v1/boards", json=payload, headers=key).status_code == 401
    created = client.post("/api/v1/boards", json=payload, headers=bearer)
    assert created.status_code == 201
    path = f"/api/v1/boards/{created.json()['id']}"
    assert (
        client.post(
            path + "/ownership-transfer",
            headers=key,
            json={"expected_revision": 0, "target_user_id": 1, "reason": "키 거부"},
        ).status_code
        == 401
    )
    assert (
        client.patch(
            path, headers=key, json={"expected_revision": 0, "reason": "키 거부", "name": "불가"}
        ).status_code
        == 401
    )
    assert (
        client.put(
            path + "/media/cover",
            headers=key,
            files={"file": ("x.png", b"image", "image/png")},
            data={"expected_revision": "0", "reason": "키 거부"},
        ).status_code
        == 401
    )
    assert (
        client.request(
            "DELETE",
            path + "/media/cover",
            headers=key,
            json={"expected_revision": 0, "reason": "키 거부"},
        ).status_code
        == 401
    )
    from tests.unit.services.test_canvas_image import encoded_image

    media = client.put(
        path + "/media/cover",
        headers=bearer,
        files={"file": ("image.png", encoded_image(), "image/png")},
        data={"expected_revision": "0", "reason": "세션 이미지"},
    )
    assert media.status_code == 200, media.text
    media_url = media.json()["media"]["url"]
    assert client.get(media_url, headers=key).status_code == 404
    assert client.get(media_url, headers=bearer).status_code == 200
    assert (
        client.get(media_url, headers={**key, "Authorization": "Bearer invalid"}).status_code == 401
    )
    grade_ids = [g["id"] for g in client.get(path + "/grades", headers=bearer).json()["items"]]
    assert client.get(path + "/grades", headers=key).status_code == 404
    for method, suffix, changes in [
        ("POST", "", {"name": "새 등급", "rank": 30}),
        ("PATCH", "/order", {"grade_ids": grade_ids}),
        ("PATCH", f"/{grade_ids[0]}", {"name": "변경"}),
        ("DELETE", f"/{grade_ids[0]}", {"replacement_grade_id": grade_ids[1]}),
    ]:
        assert (
            client.request(
                method,
                path + "/grades" + suffix,
                headers=key,
                json={"expected_revision": 0, "reason": "키 거부", **changes},
            ).status_code
            == 401
        )
    assert client.get(path + "/members", headers=key).status_code == 401
    assert (
        client.post(
            path + "/members",
            headers=key,
            json={"user_id": 1, "expected_revision": 0, "reason": "키 거부"},
        ).status_code
        == 401
    )
    assert (
        client.patch(
            path + "/members/1",
            headers=key,
            json={"expected_revision": 0, "reason": "키 거부", "status": "banned"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            path + "/member-audit",
            headers=key,
            params={"since": "2026-10-01T00:00:00Z", "until": "2026-10-28T00:00:00Z"},
        ).status_code
        == 401
    )
    assert client.post(path + "/join", headers=key).status_code == 401
    for method in ("GET", "PUT", "DELETE"):
        assert client.request(method, path + "/subscription", headers=key).status_code == 401
    assert client.delete(path + "/membership", headers=key).status_code == 401
    assert client.get(path, headers=key).status_code == 404
    assert client.get(path, headers=bearer).status_code == 200
    assert (
        client.request(
            "DELETE",
            path,
            json={"expected_revision": 0, "confirm_slug": payload["slug"]},
            headers=key,
        ).status_code
        == 401
    )
    shelves = client.get(path + "/shelves", headers=bearer).json()["items"]
    shelf_path = f"/api/v1/shelves/{shelves[0]['id']}"
    policy = client.get(path + "/policies", headers=bearer).json()["actions"]
    for method, target, body in [
        ("POST", path + "/shelves", {"name": "키 거부", "slug": "key-denied"}),
        ("PATCH", path + "/shelves/order", {"shelf_ids": [s["id"] for s in shelves]}),
        ("PATCH", shelf_path, {"name": "키 거부"}),
        ("DELETE", shelf_path, {}),
        ("GET", path + "/policies", None),
        ("PUT", path + "/policies", {"actions": policy}),
        ("GET", shelf_path + "/policies", None),
        ("PUT", shelf_path + "/policies", {"actions": policy}),
    ]:
        payload = (
            {"expected_revision": 0, "reason": "키 거부", **body} if body is not None else None
        )
        assert client.request(method, target, headers=key, json=payload).status_code == 401
    assert client.get(path + "/shelves", headers=key).status_code == 404
    assert client.get(shelf_path, headers=key).status_code == 404
    created_canvas = client.post(
        path + "/canvases",
        headers=bearer,
        json={"shelf_id": shelves[0]["id"], "title": "키 인증 경계"},
    )
    assert created_canvas.status_code == 201
    canvas_path = created_canvas.headers["location"]
    for method, target, body in [
        ("POST", path + "/canvases", {"shelf_id": shelves[0]["id"], "title": "키 거부"}),
        ("PUT", canvas_path + "/document", {"expected_revision": 0, "document": {}}),
        ("PATCH", canvas_path, {"expected_revision": 0, "title": "키 거부"}),
        ("DELETE", canvas_path, {"expected_revision": 0}),
        ("POST", canvas_path + "/restore", {"expected_revision": 0}),
        (
            "POST",
            canvas_path + "/publish",
            {
                "expected_metadata_revision": 0,
                "expected_document_revision": 0,
                "expected_publication_revision": 0,
            },
        ),
        ("POST", canvas_path + "/unpublish", {"expected_publication_revision": 0}),
        ("PUT", canvas_path + "/like", None),
        ("PUT", canvas_path + "/view", None),
        ("DELETE", canvas_path + "/like", None),
        ("POST", canvas_path + "/comments", {"body": "세션 전용"}),
        (
            "PATCH",
            canvas_path + "/comments/00000000-0000-0000-0000-000000000001",
            {"expected_revision": 0, "body": "세션 전용"},
        ),
        (
            "DELETE",
            canvas_path + "/comments/00000000-0000-0000-0000-000000000001",
            {"expected_revision": 0},
        ),
    ]:
        assert client.request(method, target, headers=key, json=body).status_code == 401
    for suffix in ("", "/document"):
        assert client.get(canvas_path + suffix, headers=key).status_code == 404
        assert client.get(canvas_path + suffix, headers=bearer).status_code == 200
        assert (
            client.get(canvas_path + suffix, headers={**key, "Authorization": "Bearer invalid"})
        ).status_code == 401
    schema = client.app.openapi()
    assert {} in schema["paths"]["/api/v1/boards"]["get"]["security"]
    for template in (
        "/api/v1/boards/{board_id}/media/{slot}/{asset_id}",
        "/api/v1/canvases/{canvas_id}",
        "/api/v1/canvases/{canvas_id}/document",
        "/api/v1/canvases/{canvas_id}/assets/{asset_id}",
    ):
        assert schema["paths"][template]["get"]["security"] == [
            {"OAuth2PasswordBearer": []},
            {},
        ]
