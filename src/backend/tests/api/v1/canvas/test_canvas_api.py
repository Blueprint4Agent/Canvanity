import asyncio
import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.common.community_errors import AssetErrorCode, CanvasErrorCode
from app.common.domain.community.canvas_document import CanvasContent
from app.common.domain.community.canvas_limits import MAX_CANVAS_DOCUMENT_REQUEST_BYTES
from app.http.dependencies.authentication import get_current_session_user, get_current_token_user
from app.http.exception_handlers import register_exception_handlers
from app.http.openapi import register_openapi_contracts
from app.modules.community.canvas.interface import (
    CanvasDocumentResult,
    CanvasDocumentSaveResult,
    CanvasModule,
    CanvasPublicationMutationResult,
)
from app.modules.community.common.exceptions import AssetException, CanvasException
from app.modules.community.common.interface import CanvasResult
from app.routers.v1.events import RealtimeStreamEvent
from app.routers.v1.router import canvas_router as router
from tests.fixtures.canvas_document_data import canvas_document

pytestmark = pytest.mark.api_test
BOARD = "00000000-0000-0000-0000-000000000001"
SHELF = "00000000-0000-0000-0000-000000000002"
CANVAS = "00000000-0000-0000-0000-000000000003"
PATH = f"/api/v1/canvases/{CANVAS}"
CREATE_PATH = f"/api/v1/boards/{BOARD}/canvases"
METADATA = {
    "id": CANVAS,
    "board_id": BOARD,
    "shelf_id": SHELF,
    "author_id": 1,
    "title": "초안",
    "summary": "",
    "status": "draft",
    "visibility": "members",
    "revision": 0,
    "trashed_at": None,
    "created_at": "2026-10-29T00:00:00Z",
    "updated_at": "2026-10-29T00:00:00Z",
}
DATA = {
    "canvas": METADATA,
    "view": "draft",
    "document_revision": 0,
    "capabilities": {
        "read_document": True,
        "edit_metadata": True,
        "edit_document": True,
        "trash": True,
        "restore": False,
    },
}
OPERATIONS = [
    ("POST", CREATE_PATH, {"shelf_id": SHELF, "title": "초안"}, "create", 201),
    ("GET", PATH, None, "get", 200),
    ("GET", PATH + "/document", None, "document", 200),
    (
        "PUT",
        PATH + "/document",
        {"expected_revision": 0, "document": {}},
        "save_document",
        200,
    ),
    ("PATCH", PATH, {"expected_revision": 0, "title": "수정"}, "change", 200),
    ("DELETE", PATH, {"expected_revision": 0}, "trash", 204),
    ("POST", PATH + "/restore", {"expected_revision": 0}, "restore", 200),
    (
        "POST",
        PATH + "/publish",
        {
            "expected_metadata_revision": 0,
            "expected_document_revision": 0,
            "expected_publication_revision": 0,
        },
        "publish",
        200,
    ),
    ("POST", PATH + "/unpublish", {"expected_publication_revision": 0}, "unpublish", 200),
]


@pytest.fixture
def canvas_api(sample_user, mock_module):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_session_user] = lambda: sample_user
    app.dependency_overrides[get_current_token_user] = lambda: sample_user
    module = mock_module(CanvasModule)
    return TestClient(app), module


@pytest.mark.parametrize("method,path,body,operation,status", OPERATIONS)
def test_canvas_router_success_contract(canvas_api, method, path, body, operation, status):
    client, module = canvas_api
    result = (
        1
        if operation == "trash"
        else CanvasDocumentResult(document=CanvasContent(), revision=0)
        if operation == "document"
        else CanvasDocumentSaveResult(revision=1)
        if operation == "save_document"
        else CanvasPublicationMutationResult(
            metadata_revision=0, document_revision=0, publication_revision=0, publication=None
        )
        if operation in {"publish", "unpublish"}
        else TypeAdapter(CanvasResult).validate_python(DATA)
    )
    getattr(module, operation).return_value = result
    response = client.request(method, path, json=body)
    assert response.status_code == status, response.text
    assert response.headers["cache-control"] == "private, no-store"
    if status == 204:
        assert response.content == b"" and response.headers["x-canvas-revision"] == "1"
    else:
        assert response.json() == TypeAdapter(type(result)).dump_python(result, mode="json")
    if status == 201:
        assert response.headers["location"] == PATH
    getattr(module, operation).assert_awaited_once()


def test_document_route_serializes_typed_engine_objects_and_layer_order(canvas_api):
    client, module = canvas_api
    fixture = Path(__file__).parents[3] / "fixtures" / "canvas_content_v1.json"
    raw = json.loads(fixture.read_text(encoding="utf-8"))
    module.document.return_value = CanvasDocumentResult(
        document=CanvasContent.model_validate(raw), revision=0
    )
    response = client.get(PATH + "/document")
    assert response.status_code == 200
    assert response.json() == {"document": raw, "revision": 0, "view": "draft"}
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize(
    "method,path,body,operation,status", [op for op in OPERATIONS if op[0] != "GET"]
)
def test_all_draft_routes_require_session(canvas_api, method, path, body, operation, status):
    client, module = canvas_api
    client.app.dependency_overrides.pop(get_current_session_user)
    client.app.dependency_overrides.pop(get_current_token_user)
    assert client.request(method, path, json=body).status_code == 401
    getattr(module, operation).assert_not_awaited()


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"title": None},
        {"title": " "},
        {"title": "a" * 201},
        {"summary": None},
        {"summary": "a" * 501},
        {"shelf_id": None},
        {"shelf_id": "invalid"},
        {"visibility": None},
        {"visibility": "private"},
        {"author_id": 2},
        {"board_id": BOARD},
        {"status": "published"},
        {"status": "trashed"},
        {"tag_ids": None},
        {"tag_ids": [None]},
        {"tag_ids": ["invalid"]},
        {"tag_ids": [CANVAS] * 2},
        {"tag_ids": [f"00000000-0000-0000-0000-{i:012d}" for i in range(11)]},
        {"thumbnail_asset_id": SHELF},
        {"published_at": "2026-10-29T00:00:00Z"},
        {"document": {}},
        {"expected_document_revision": 0},
    ],
)
def test_canvas_patch_accepts_only_supported_metadata_fields(canvas_api, changes):
    client, module = canvas_api
    response = client.patch(PATH, json={"expected_revision": 0, **changes})
    assert response.status_code == 422, response.text
    module.change.assert_not_awaited()


@pytest.mark.parametrize("revision", [-1, 2**63, True, 1.5, "1"])
def test_metadata_revision_uses_strict_database_integer_range(canvas_api, revision):
    client, module = canvas_api
    assert (
        client.patch(PATH, json={"expected_revision": revision, "title": "변경"}).status_code == 422
    )
    module.change.assert_not_awaited()


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "draft"},
        {"author_id": 1},
        {"board_id": BOARD},
        {"title": " "},
        {"document": {}},
        {"visibility": "invalid"},
    ],
)
def test_canvas_creation_rejects_invalid_and_server_owned_fields(canvas_api, fields):
    client, module = canvas_api
    response = client.post(CREATE_PATH, json={"shelf_id": SHELF, "title": "초안", **fields})
    assert response.status_code == 422
    module.create.assert_not_awaited()


@pytest.mark.parametrize(
    "tags",
    [
        None,
        [None],
        ["invalid"],
        [CANVAS, CANVAS],
        [f"00000000-0000-0000-0000-{i:012d}" for i in range(11)],
    ],
)
def test_creation_rejects_invalid_tag_selection(canvas_api, tags):
    client, module = canvas_api
    result = client.post(CREATE_PATH, json={"shelf_id": SHELF, "title": "초안", "tag_ids": tags})
    assert result.status_code == 422
    module.create.assert_not_awaited()


@pytest.mark.parametrize(
    "method,path,operation,body",
    [
        ("POST", CREATE_PATH, "create", {"shelf_id": SHELF, "title": "초안"}),
        ("PATCH", PATH, "change", {"expected_revision": 0}),
    ],
)
def test_creation_and_metadata_patch_accept_tag_ids_and_return_tag_summaries(
    canvas_api, method, path, operation, body
):
    client, module = canvas_api
    data = deepcopy(DATA)
    data["canvas"]["tags"] = [{"id": CANVAS, "name": "한글"}]
    getattr(module, operation).return_value = TypeAdapter(CanvasResult).validate_python(data)
    response = client.request(method, path, json={**body, "tag_ids": [CANVAS]})
    assert response.status_code in {200, 201}, response.text
    assert response.json()["canvas"]["tags"] == data["canvas"]["tags"]
    assert [str(tag_id) for tag_id in getattr(module, operation).call_args.args[-1].tag_ids] == [
        CANVAS
    ]


@pytest.mark.parametrize("suffix,operation", [("", "get"), ("/document", "document")])
def test_unknown_view_is_not_exposed(canvas_api, suffix, operation):
    client, module = canvas_api
    assert client.get(PATH + suffix, params={"view": "invalid"}).status_code == 422
    getattr(module, operation).assert_not_awaited()


@pytest.mark.parametrize("suffix,operation", [("", "get"), ("/document", "document")])
@pytest.mark.parametrize("view", [None, "draft", "publication"])
def test_optional_reads_forward_identity_and_explicit_view(canvas_api, suffix, operation, view):
    client, module = canvas_api
    client.app.dependency_overrides.pop(get_current_token_user)
    getattr(module, operation).side_effect = CanvasException(CanvasErrorCode.NOT_FOUND)
    response = client.get(PATH + suffix, params={"view": view} if view else {})
    assert response.status_code == 404
    assert getattr(module, operation).await_args.args[0] is None
    assert getattr(module, operation).await_args.kwargs == {"view": view}


@pytest.mark.parametrize("revision", [-1, 2**63, True, 1.5, "1", None])
@pytest.mark.parametrize(
    "field",
    ["expected_metadata_revision", "expected_document_revision", "expected_publication_revision"],
)
def test_publish_revision_clocks_are_strict_and_independent(canvas_api, revision, field):
    client, module = canvas_api
    fields = dict.fromkeys(
        [
            "expected_metadata_revision",
            "expected_document_revision",
            "expected_publication_revision",
        ],
        0,
    )
    fields[field] = revision
    assert client.post(PATH + "/publish", json=fields).status_code == 422
    module.publish.assert_not_awaited()


@pytest.mark.parametrize(
    "suffix,fields",
    [
        ("publish", {}),
        ("publish", {"expected_document_revision": 0, "expected_metadata_revision": 0}),
        ("publish", {"expected_revision": 0}),
        ("unpublish", {"expected_revision": 0}),
        ("unpublish", {"expected_publication_revision": True}),
        ("unpublish", {"expected_publication_revision": 0, "status": "draft"}),
    ],
)
def test_publication_actions_reject_missing_wrong_and_extra_fields(canvas_api, suffix, fields):
    client, module = canvas_api
    assert client.post(PATH + "/" + suffix, json=fields).status_code == 422
    getattr(module, suffix).assert_not_awaited()


@pytest.mark.parametrize("revision", [-1, 2**63, True, 1.5, "1", None])
def test_document_revision_requires_strict_database_integer(canvas_api, revision):
    client, module = canvas_api
    response = client.put(PATH + "/document", json={"expected_revision": revision, "document": {}})
    assert response.status_code == 422
    module.save_document.assert_not_awaited()


@pytest.mark.parametrize(
    "fields",
    [
        {"document": None},
        {"document": {"schema_version": 2}},
        {"document": {"files": {}}},
        {"expected_document_revision": 0},
        {"title": "제목은 메타데이터"},
        {"view": "publication"},
    ],
)
def test_document_save_validates_schema_and_rejects_extra_fields(canvas_api, fields):
    client, module = canvas_api
    response = client.put(
        PATH + "/document", json={"expected_revision": 0, "document": {}, **fields}
    )
    assert response.status_code == 422
    module.save_document.assert_not_awaited()


def test_normalized_document_byte_limit_is_validation_error_below_transport_limit(canvas_api):
    client, module = canvas_api
    document = canvas_document()
    template = document["nodes"][0]
    document["nodes"], document["edges"] = [], []
    for index in range(18):
        node = deepcopy(template)
        node["id"] = node["engine_element"]["id"] = f"text-{index}"
        node["engine_element"]["text"] = node["engine_element"]["originalText"] = "한" * 19_500
        document["nodes"].append(node)
    document["element_order"] = [node["id"] for node in document["nodes"]]
    body = json.dumps({"expected_revision": 0, "document": document}, ensure_ascii=False).encode()
    assert len(body) < MAX_CANVAS_DOCUMENT_REQUEST_BYTES
    response = client.put(
        PATH + "/document", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    module.save_document.assert_not_awaited()


def test_raw_request_limit_accepts_exact_boundary_and_replays_normal_body_dto(canvas_api):
    client, module = canvas_api
    module.save_document.return_value = CanvasDocumentSaveResult(revision=1)
    body = b'{"expected_revision":0,"document":{}}'
    body += b" " * (MAX_CANVAS_DOCUMENT_REQUEST_BYTES - len(body))
    response = client.put(
        PATH + "/document", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 200
    form = module.save_document.await_args.args[2]
    assert form.expected_revision == 0 and form.document == CanvasContent()


@pytest.mark.parametrize("declared_length", [None, "1"])
def test_chunked_and_false_length_are_counted_before_json_decode(canvas_api, declared_length):
    client, module = canvas_api
    consumed, sent = [], []
    chunks = [b"x" * (64 * 1024)] * 33 + [b"x", b"must not be read"]

    async def receive():
        index = len(consumed)
        consumed.append(index)
        return {"type": "http.request", "body": chunks[index], "more_body": index < len(chunks) - 1}

    async def send(message):
        sent.append(message)

    headers = [(b"content-type", b"application/json")]
    if declared_length is not None:
        headers.append((b"content-length", declared_length.encode()))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "PUT",
        "scheme": "http",
        "path": PATH + "/document",
        "raw_path": (PATH + "/document").encode(),
        "query_string": b"",
        "headers": headers,
        "client": ("testclient", 123),
        "server": ("testserver", 80),
        "root_path": "",
    }
    asyncio.run(client.app(scope, receive, send))
    assert sent[0]["status"] == 413
    assert json.loads(sent[1]["body"])["detail"]["error"] == "CANVAS_DOCUMENT_TOO_LARGE"
    assert len(consumed) == 34
    module.save_document.assert_not_awaited()


@pytest.mark.parametrize(
    "error,status",
    [
        (CanvasException(CanvasErrorCode.DOCUMENT_CONFLICT, {"current_revision": 9}), 409),
        (CanvasException(CanvasErrorCode.INVALID_STATE), 409),
        (CanvasException(CanvasErrorCode.FORBIDDEN), 403),
        (CanvasException(CanvasErrorCode.NOT_FOUND), 404),
        (CanvasException(CanvasErrorCode.UNAVAILABLE), 503),
        (AssetException(AssetErrorCode.INVALID_REFERENCE), 422),
    ],
)
def test_document_save_propagates_declared_domain_errors(canvas_api, error, status):
    client, module = canvas_api
    module.save_document.side_effect = error
    response = client.put(PATH + "/document", json={"expected_revision": 0, "document": {}})
    assert response.status_code == status
    assert response.json()["detail"]["error"] == error.code
    if error.code == CanvasErrorCode.DOCUMENT_CONFLICT:
        assert response.json()["detail"]["details"] == {"current_revision": 9}


def test_document_save_openapi_preserves_asset_and_request_validation_422(canvas_api):
    client, _ = canvas_api
    register_openapi_contracts(client.app, RealtimeStreamEvent)
    operation = client.app.openapi()["paths"]["/api/v1/canvases/{canvas_id}/document"]["put"]
    assert operation["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/CanvasDocumentSaveForm"
    )
    assert {"200", "401", "403", "404", "409", "413", "422", "503"} <= operation["responses"].keys()
    schema = operation["responses"]["422"]["content"]["application/json"]["schema"]
    assert {item["$ref"] for item in schema["anyOf"]} == {
        "#/components/schemas/AssetErrorResponse",
        "#/components/schemas/CanvasDocumentValidationErrorResponse",
    }
