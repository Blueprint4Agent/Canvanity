import asyncio
import threading
from unittest.mock import AsyncMock, Mock

import pytest
from celery.contrib.testing.worker import start_worker

from app.infrastructure.celery.config import CeleryConfig
from app.infrastructure.celery.provider import create_celery_app, task_publisher
from app.infrastructure.observability.request_context import (
    reset_request_context,
    set_request_context,
)
from app.infrastructure.observability.task_context import get_task_context
from app.infrastructure.redis.config import RedisSettings


def test_celery_broker_is_independent_of_api_fakeredis() -> None:
    """Scenario: API fakeredis does not become a standalone worker broker."""
    # Given: API in-memory mode with an explicit real broker.
    settings = CeleryConfig(
        REDIS_URL="redis://localhost:6379/0", CELERY_BROKER_URL="redis://localhost:6380/2"
    )
    app = create_celery_app(settings)
    # When: configuring a standalone worker.
    # Then: it uses the real broker and safe serialization, with a bounded lifecycle outbox recovery schedule.
    assert app.conf.broker_url == "redis://localhost:6380/2"
    assert app.conf.accept_content == ["json"]
    assert app.conf.result_backend is None
    assert app.conf.beat_schedule == {
        "lifecycle-mail-outbox": {"task": "b4fastapi.notifications.drain", "schedule": 60.0},
        "billing-reconciliation": {"task": "b4fastapi.billing.reconcile", "schedule": 300.0},
        "canvas-asset-cleanup": {"task": "canvanity.assets.cleanup", "schedule": 60.0},
        "canvas-view-retention": {"task": "canvanity.canvas_stats.cleanup", "schedule": 3600.0},
    }
    assert {"app.workers.assets", "app.workers.canvas_stats"} <= set(app.conf.include)
    assert app.conf.task_acks_late
    assert app.conf.task_time_limit < app.conf.broker_transport_options["visibility_timeout"]
    app.close()


def test_celery_fallback_encodes_redis_password() -> None:
    """Scenario: the default broker reuses encoded Redis connection settings."""
    # Given: reserved characters in a synthetic password.
    redis = RedisSettings(REDIS_PASSWORD="p@ss/word", REDIS_DB=3)
    settings = CeleryConfig(CELERY_BROKER_URL="", REDIS_URL=redis.REDIS_URL)
    # When: resolving the fallback broker.
    # Then: the password stays encoded and the database is preserved.
    assert settings.celery_broker_url == settings.REDIS_URL
    assert ":p%40ss%2Fword@" in settings.celery_broker_url
    assert settings.celery_broker_url.endswith("/3")


def test_publish_runs_off_event_loop_and_propagates_trace(monkeypatch) -> None:
    """Scenario: async publication hides payload displays and preserves correlation."""
    # Given: a fake broker publisher and active request context.
    caller_thread = threading.get_ident()
    calls = []

    def send_task(name, **kwargs):
        calls.append((name, kwargs, threading.get_ident()))

    monkeypatch.setattr("app.infrastructure.celery.provider.celery_app.send_task", send_task)
    tokens = set_request_context(request_id="request", trace_id="origin-trace")
    try:
        # When: publishing from async code.
        task_id = asyncio.run(task_publisher.publish("b4fastapi.probe", payload={}))
    finally:
        reset_request_context(tokens)
    # Then: synchronous broker I/O ran elsewhere with explicit correlation.
    name, options, publish_thread = calls[0]
    assert name == "b4fastapi.probe"
    assert publish_thread != caller_thread
    assert options["task_id"] == task_id
    assert options["headers"] == {"trace_id": "origin-trace"}
    assert options["kwargsrepr"] == "<redacted>"


def test_publish_failure_is_not_reported_as_success(monkeypatch) -> None:
    """Scenario: broker failure propagates to the calling service."""
    # Given: an unavailable broker.
    monkeypatch.setattr(
        "app.infrastructure.celery.provider.celery_app.send_task",
        Mock(side_effect=ConnectionError("broker unavailable")),
    )
    # When: publishing a task.
    # Then: callers can normalize the failure rather than receiving a false receipt.
    with pytest.raises(ConnectionError):
        asyncio.run(task_publisher.publish("b4fastapi.probe", payload={}))


def test_worker_consumes_messages_and_clears_context(monkeypatch) -> None:
    """Scenario: a real worker consumes serialized messages and isolates task context."""
    # Given: isolated transports and SMTP startup (never use developer credentials).
    monkeypatch.setattr("app.workers.mail.mail_transport.initialize", AsyncMock())
    app = create_celery_app(
        CeleryConfig(
            REDIS_URL="redis://localhost:6379/0",
            CELERY_BROKER_URL="memory://",
            CELERY_QUEUE="test.celery",
        )
    )
    app.conf.update(result_backend="cache+memory://", task_ignore_result=False)

    @app.task(name="test.context")
    def context():
        return list(get_task_context())

    @app.task(name="test.failure")
    def failure():
        raise ValueError("test failure")

    try:
        with start_worker(app, pool="solo", perform_ping_check=False, shutdown_timeout=10):
            # When: handling success, failure, then a message without trace headers.
            first = context.apply_async(headers={"trace_id": "trace-one"})
            assert first.get(timeout=10) == [first.id, "trace-one"]
            failed = failure.delay()
            with pytest.raises(ValueError, match="test failure"):
                failed.get(timeout=10)
            last = context.delay()
            # Then: the worker survives and does not reuse the preceding task's trace.
            assert last.get(timeout=10) == [last.id, ""]
            assert get_task_context() == ("", "")
    finally:
        app.close()


def test_billing_worker_reports_failed_users_and_always_disposes_db(monkeypatch):

    from app.workers import billing

    reconcile = AsyncMock(side_effect=[(17,), RuntimeError("batch lookup failed")])
    dispose = AsyncMock()
    warn = Mock()
    monkeypatch.setattr(
        "app.usecases.billing_subscription.reconcile_subscriptions.reconcile_subscriptions",
        reconcile,
    )
    monkeypatch.setattr(billing, "dispose_db", dispose)
    monkeypatch.setattr(billing.logger, "warning", warn)

    billing.reconcile_billing.run()
    warn.assert_called_once_with("Subscription reconciliation failed (user_id=%s).", 17)
    dispose.assert_awaited_once()
    with pytest.raises(RuntimeError, match="batch lookup failed"):
        billing.reconcile_billing.run()
    assert dispose.await_count == 2


def test_cleanup_workers_bind_storage_and_release_resources_on_failure(monkeypatch, tmp_path):
    """Scenario: a failed Beat run releases its own storage and DB even inside a bound context."""
    from app.infrastructure.object_storage import provider
    from app.infrastructure.object_storage.config import StorageConfig
    from app.infrastructure.object_storage.identity import object_storage_location
    from app.workers import assets, canvas_stats

    config = StorageConfig(
        APP_MODE="development", OBJECT_STORAGE_PROVIDER="local", OBJECT_STORAGE_LOCAL_ROOT=tmp_path
    )
    worker_client = AsyncMock()
    dispose = AsyncMock()
    create = AsyncMock(return_value=worker_client)
    monkeypatch.setattr(provider, "storage_config", config)
    monkeypatch.setattr(provider, "create_object_storage", create)
    monkeypatch.setattr(assets, "dispose_db", dispose)
    monkeypatch.setattr(canvas_stats, "dispose_db", dispose)
    outer = Mock()
    client_token = provider.request_storage.set(outer)
    location_token = provider.request_storage_location.set(outer)

    async def fail(*, limit, retry_id):
        assert provider.provide_object_storage() is worker_client
        assert provider.provide_storage_location() == object_storage_location(config)
        assert limit == 20 and retry_id is None
        raise RuntimeError("failed drain")

    monkeypatch.setattr("app.usecases.community_cleanup.cleanup_assets.cleanup_assets", fail)
    monkeypatch.setattr(
        "app.usecases.community_cleanup.prune_canvas_views.cleanup_canvas_views",
        AsyncMock(side_effect=RuntimeError("failed prune")),
    )
    try:
        with pytest.raises(RuntimeError, match="failed drain"):
            assets.cleanup_assets.run()
        worker_client.close.assert_awaited_once()
        assert provider.provide_object_storage() is outer
        assert provider.provide_storage_location() is outer
        with pytest.raises(RuntimeError, match="failed prune"):
            canvas_stats.cleanup_canvas_view_records.run()
        create.assert_awaited_once_with(config)
        assert dispose.await_count == 2
    finally:
        provider.request_storage_location.reset(location_token)
        provider.request_storage.reset(client_token)
