import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.config.runtime import telemetry_config
from app.infrastructure.observability import logging as log_config, tracing
from app.infrastructure.observability.request_context import TRACE_ID_HEADER


@pytest.mark.parametrize("level", [logging.INFO, logging.DEBUG])
def test_server_trace_keeps_correlation_without_request_query(monkeypatch, caplog, level):
    """OAuth receives the query while access logs and exported spans keep only safe metadata."""
    from app.main import create_app

    exporter = InMemorySpanExporter()
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(tracing, "_TRACER_PROVIDER", provider)
    monkeypatch.setattr(tracing, "_REDIS_INSTRUMENTED", True)
    monkeypatch.setattr(telemetry_config, "TRACING_ENABLED", True)
    monkeypatch.setattr(telemetry_config, "LOGS_ENABLED", False)
    monkeypatch.setattr(log_config, "_REQUEST_CONTEXT_LOG_ENABLED", level == logging.DEBUG)
    application = create_app()
    try:
        with caplog.at_level(level, logger="uvicorn.access"):
            response = TestClient(application).get(
                "/api/v1/auth/oauth/google/callback",
                params={
                    "code": "private-code",
                    "state": "private-state",
                    "q": "private-search",
                    "error": "private-provider",
                },
                follow_redirects=False,
            )
        (span,) = exporter.get_finished_spans()
    finally:
        tracing.FastAPIInstrumentor.uninstrument_app(application)
        provider.shutdown()

    assert response.status_code == 307
    assert "error=private-provider" in response.headers["location"]
    (record,) = [r for r in caplog.records if r.name == "uvicorn.access"]
    assert record.error_code == "OAUTH_PROVIDER_ERROR"
    assert span.kind == trace.SpanKind.SERVER
    assert span.attributes["http.route"] == record.http_route
    assert (
        trace.format_trace_id(span.context.trace_id)
        == record.trace_id
        == response.headers[TRACE_ID_HEADER]
    )
    assert "private-" not in repr(record.__dict__)
    assert "private-" not in span.to_json()


def test_tracing_setup_is_noop_when_disabled() -> None:
    original_tracing_enabled = telemetry_config.TRACING_ENABLED
    object.__setattr__(telemetry_config, "TRACING_ENABLED", False)
    app = FastAPI()

    try:
        setup_result = tracing.setup_tracing(app)
    finally:
        object.__setattr__(telemetry_config, "TRACING_ENABLED", original_tracing_enabled)

    assert setup_result is None
    assert not any(
        "OpenTelemetryMiddleware" in repr(middleware.cls) for middleware in app.user_middleware
    )


def test_trace_sample_ratio_is_clamped() -> None:
    original_ratio = telemetry_config.OTEL_TRACE_SAMPLE_RATIO
    try:
        object.__setattr__(telemetry_config, "OTEL_TRACE_SAMPLE_RATIO", -1.0)
        assert tracing._trace_sample_ratio() == 0.0

        object.__setattr__(telemetry_config, "OTEL_TRACE_SAMPLE_RATIO", 2.0)
        assert tracing._trace_sample_ratio() == 1.0
    finally:
        object.__setattr__(telemetry_config, "OTEL_TRACE_SAMPLE_RATIO", original_ratio)
