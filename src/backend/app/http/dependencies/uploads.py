"""Bound upload bodies before JSON or multipart decoding and close open files."""

import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import Request, Response, UploadFile
from fastapi.routing import APIRoute
from starlette.types import Message

from app.common.community_errors import AssetErrorCode, BoardErrorCode, CanvasErrorCode
from app.common.domain.community.asset_limits import MAX_BOARD_MEDIA_REQUEST_BYTES
from app.common.domain.community.board_layout_limits import MAX_BOARD_LAYOUT_REQUEST_BYTES
from app.common.domain.community.canvas_limits import MAX_CANVAS_DOCUMENT_REQUEST_BYTES
from app.common.exceptions import DomainError


class _UploadTooLarge(DomainError):
    def __init__(self, code: BoardErrorCode | CanvasErrorCode | AssetErrorCode):
        self.code = code
        super().__init__()


def parse_multipart_integer(value: object) -> int:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{1,10}", value) is None:
        raise ValueError("Use an unsigned ASCII decimal integer.")
    return int(value)


@asynccontextmanager
async def upload_chunks(file: UploadFile) -> AsyncIterator[AsyncIterator[bytes]]:
    async def chunks() -> AsyncIterator[bytes]:
        while chunk := await file.read(64 * 1024):
            yield chunk

    try:
        yield chunks()
    finally:
        await file.close()


async def _bounded_request(request: Request, limit: int, failure: DomainError) -> Request:
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise failure
        body.extend(chunk)

    payload = bytes(body)
    replayed = False

    async def receive() -> Message:
        nonlocal replayed
        if not replayed:
            replayed = True
            return {"type": "http.request", "body": payload, "more_body": False}
        return await request.receive()

    return Request(request.scope, receive=receive)


class BoardLayoutRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def bounded_layout(request: Request) -> Response:
            bounded = await _bounded_request(
                request,
                MAX_BOARD_LAYOUT_REQUEST_BYTES,
                _UploadTooLarge(BoardErrorCode.LAYOUT_TOO_LARGE),
            )
            return await handler(bounded)

        return bounded_layout


class CanvasDocumentRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def bounded_document(request: Request) -> Response:
            bounded = await _bounded_request(
                request,
                MAX_CANVAS_DOCUMENT_REQUEST_BYTES,
                _UploadTooLarge(CanvasErrorCode.DOCUMENT_TOO_LARGE),
            )
            return await handler(bounded)

        return bounded_document


class BoardMediaRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def bounded_upload(request: Request) -> Response:
            if request.method != "PUT":
                return await handler(request)
            bounded = await _bounded_request(
                request, MAX_BOARD_MEDIA_REQUEST_BYTES, _UploadTooLarge(AssetErrorCode.TOO_LARGE)
            )
            async with bounded.form(max_files=1, max_fields=2, max_part_size=2048):
                return await handler(bounded)

        return bounded_upload
