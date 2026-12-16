"""Like transport delegates identity and preserves session/public-read boundaries."""

from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.common.community_errors import CanvasErrorCode
from app.http.dependencies.authentication import get_current_session_user, get_current_token_user
from app.http.exception_handlers import register_exception_handlers
from app.http.openapi import register_openapi_contracts
from app.modules.community.canvas_like.interface import CanvasLikeModule
from app.modules.community.common.exceptions import CanvasException
from app.modules.community.common.interface import CanvasLikeResult
from app.routers.v1.events import RealtimeStreamEvent
from app.routers.v1.router import canvas_router as router

pytestmark = pytest.mark.api_test
ID = UUID(int=1)
PATH = f"/api/v1/canvases/{ID}/like"


@pytest.fixture
def api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    module = mock_module(CanvasLikeModule)
    module.get.return_value = module.set.return_value = CanvasLikeResult(count=2, liked=True)
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    app.dependency_overrides[get_current_token_user] = lambda: None
    return TestClient(app), module


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_delegation_cache_and_openapi(api, sample_user, method):
    client, module = api
    response = client.request(method, PATH)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json() == {"count": 2, "liked": True}
    if method == "GET":
        module.get.assert_awaited_once_with(None, ID)
    else:
        module.set.assert_awaited_once_with(sample_user.id, ID, liked=method == "PUT")
    register_openapi_contracts(client.app, RealtimeStreamEvent)
    operation = client.app.openapi()["paths"]["/api/v1/canvases/{canvas_id}/like"][method.lower()]
    assert operation["security"] == (
        [{"OAuth2PasswordBearer": []}, {}] if method == "GET" else [{"OAuth2PasswordBearer": []}]
    )
    assert {"200", "401", "404", "422", "503"} <= operation["responses"].keys()
    if method != "GET":
        assert "403" in operation["responses"]


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "key"}, {"Authorization": "Bearer bad"}])
def test_write_requires_session(api, method, headers):
    client, module = api
    del client.app.dependency_overrides[get_current_session_user]
    assert client.request(method, PATH, headers=headers).status_code == 401
    module.set.assert_not_awaited()


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
@pytest.mark.parametrize(
    "code,status", [(CanvasErrorCode.NOT_FOUND, 404), (CanvasErrorCode.UNAVAILABLE, 503)]
)
def test_domain_failure(api, method, code, status):
    client, module = api
    module.get.side_effect = module.set.side_effect = CanvasException(code)
    response = client.request(method, PATH)
    assert response.status_code == status
    assert response.json()["detail"]["error"] == code.value
