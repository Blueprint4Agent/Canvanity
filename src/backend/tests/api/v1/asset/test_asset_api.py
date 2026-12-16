from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.common.domain.community.asset import AssetResponse
from app.http.dependencies.authentication import get_current_session_user, get_current_token_user
from app.http.exception_handlers import register_exception_handlers
from app.modules.community.asset.interface import AssetModule
from app.routers.v1.asset import router

pytestmark = pytest.mark.api_test
CANVAS = "00000000-0000-0000-0000-000000000001"
ASSET = "00000000-0000-0000-0000-000000000002"
PATH = f"/api/v1/canvases/{CANVAS}/assets"
URL = f"{PATH}/{ASSET}"
DATA = dict(
    id=ASSET,
    canvas_id=CANVAS,
    content_type="image/webp",
    byte_size=24,
    width=10,
    height=12,
    frame_count=1,
    state="ready",
    expires_at=None,
    created_at="2026-10-29T00:00:00Z",
    url=URL,
)


@pytest.fixture
def asset_api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    app.dependency_overrides[get_current_token_user] = lambda: sample_user
    module = mock_module(AssetModule)
    return TestClient(app), module


def test_upload_binary_read_and_deferred_delete_contract(asset_api):
    client, module = asset_api
    module.upload.return_value = TypeAdapter(AssetResponse).validate_python(DATA)
    module.read.return_value = b"normalized-webp"
    response = client.post(PATH, files={"file": ("image.png", b"png", "image/png")})
    assert response.status_code == 201 and response.json() == TypeAdapter(
        AssetResponse
    ).dump_python(module.upload.return_value, mode="json")
    assert response.headers["location"] == URL
    assert response.headers["cache-control"] == "private, no-store"
    assert module.upload.await_args.args[:2] == (1, UUID(CANVAS))
    image = client.get(URL)
    assert image.status_code == 200 and image.content == b"normalized-webp"
    assert image.headers["content-type"] == "image/webp"
    assert image.headers["x-content-type-options"] == "nosniff"
    assert image.headers["cache-control"] == "private, no-store"
    assert ASSET in image.headers["content-disposition"]
    deleted = client.delete(URL)
    assert deleted.status_code == 204 and deleted.content == b""
    module.delete.assert_awaited_once_with(1, UUID(CANVAS), UUID(ASSET))
    content = client.app.openapi()["paths"]["/api/v1/canvases/{canvas_id}/assets/{asset_id}"][
        "get"
    ]["responses"]["200"]["content"]
    assert content == {"image/webp": {"schema": {"type": "string", "format": "binary"}}}


@pytest.mark.parametrize("method,path", [("POST", PATH), ("DELETE", URL)])
def test_images_require_session_bearer(asset_api, method, path):
    client, module = asset_api
    client.app.dependency_overrides.pop(get_current_session_user)
    client.app.dependency_overrides.pop(get_current_token_user)
    response = client.request(method, path, files={"file": ("a.png", b"x")})
    assert response.status_code == 401
    assert not module.mock_calls


@pytest.mark.parametrize(
    "path,files", [(PATH, None), (PATH.replace(CANVAS, "invalid"), {"file": ("a", b"x")})]
)
def test_upload_requires_file_and_uuid(asset_api, path, files):
    client, module = asset_api
    assert client.post(path, files=files).status_code == 422
    module.upload.assert_not_awaited()
