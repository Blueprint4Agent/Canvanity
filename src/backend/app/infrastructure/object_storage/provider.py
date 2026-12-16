from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from urllib.parse import urlsplit

from fastapi import FastAPI

from app.common.logging import get_logger
from app.config.runtime import storage_config
from app.infrastructure.object_storage.base import ActiveStorage, ObjectStorage, StorageError
from app.infrastructure.object_storage.client import create_object_storage
from app.infrastructure.object_storage.config import StorageConfig
from app.infrastructure.object_storage.identity import StorageLocation, object_storage_location
from app.infrastructure.observability.startup_display import shutdown_step, startup_step

logger = get_logger(__name__)


def storage_connection() -> tuple[str, str | None, int | None]:
    transport, storage_port = "filesystem", None
    if storage_config.OBJECT_STORAGE_PROVIDER != "local":
        transport = "https"
        storage_port = 443
        endpoint = storage_config.OBJECT_STORAGE_S3_ENDPOINT_URL
        if endpoint:
            try:
                parsed = urlsplit(endpoint)
                transport = parsed.scheme if parsed.scheme in {"https", "http"} else None
                storage_port = (
                    (parsed.port or (443 if transport == "https" else 80)) if transport else None
                )
            except ValueError:
                transport, storage_port = None, None
    return storage_config.OBJECT_STORAGE_PROVIDER, transport, storage_port


# Each ASGI app owns its storage client. Concurrent apps must not share a global client.
request_storage_location: ContextVar[StorageLocation | None] = ContextVar(
    "request_storage_location", default=None
)
request_storage: ContextVar[ObjectStorage | None] = ContextVar("request_storage", default=None)


@asynccontextmanager
async def object_storage_lifespan(app: FastAPI, settings: StorageConfig) -> AsyncIterator[None]:
    storage: ObjectStorage | None = None
    provider = settings.OBJECT_STORAGE_PROVIDER
    try:
        logger.info("Object storage startup check started (provider=%s).", provider)
        try:
            with startup_step("storage"):
                storage = await create_object_storage(settings)
                await storage.check_connection()
        except (StorageError, ValueError) as exc:
            code = exc.code.value if isinstance(exc, StorageError) else "invalid_configuration"
            logger.error(
                "Object storage startup check failed (provider=%s, code=%s).", provider, code
            )
            raise
        logger.info("Object storage startup check succeeded (provider=%s).", provider)
        app.state.object_storage_location = object_storage_location(settings)
        app.state.object_storage = storage
        yield
    finally:
        if storage is not None:
            try:
                with shutdown_step("storage"):
                    await storage.close()
            finally:
                if getattr(app.state, "object_storage", None) is storage:
                    del app.state.object_storage
                    del app.state.object_storage_location


def provide_object_storage() -> ObjectStorage:
    storage = request_storage.get()
    if storage is None:
        raise RuntimeError("Object storage is unavailable outside the application lifespan")
    return storage


def provide_storage_location() -> StorageLocation:
    location = request_storage_location.get()
    if location is None:
        raise RuntimeError("Storage location is unavailable outside the application lifespan")
    return location


def provide_active_storage() -> ActiveStorage:
    client = provide_object_storage()
    location = request_storage_location.get() or object_storage_location(storage_config)
    return ActiveStorage(client, location.fingerprint)


@asynccontextmanager
async def worker_storage() -> AsyncIterator[None]:
    """Bind the worker's private storage client and its matching cleanup location."""
    location = object_storage_location(storage_config)
    storage = await create_object_storage(storage_config)
    client_token = request_storage.set(storage)
    location_token = request_storage_location.set(location)
    try:
        yield
    finally:
        request_storage_location.reset(location_token)
        request_storage.reset(client_token)
        await storage.close()
