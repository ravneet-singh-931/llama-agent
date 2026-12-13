"""The trace budget belongs to chat, not to health checks.

Observed in a live Phoenix instance after wiring self-hosted tracing: the trace
table was a wall of identical `GET /health` rows, with the one real conversation
buried among them - and each request also contributed three `http receive` /
`http send` child spans from the ASGI middleware.

Two separate costs, and the second is worse than the first:

  volume    Render probes /health every 5 s. That is ~17,000 spans a day, kept
            for the retention window, in a SQLite file on a 512 MB instance.
            The noise does not just look untidy - it occupies the space the
            chat traces need.

  shape     For a streamed chat response the ASGI middleware emits a send span
            per chunk. One conversation therefore renders as dozens of identical
            rows, which is why the trace looked "messy" rather than wrong. Those
            spans carry nothing the parent span does not already record.

The filters are applied in `FastAPIInstrumentor.instrument_app`, not in the
Phoenix UI, because a UI filter hides the noise without stopping it being
stored. These tests pin the matcher behaviour the filter depends on.
"""
from opentelemetry.instrumentation.asgi import parse_excluded_urls


def test_health_checks_are_excluded_from_tracing():
    excluded = parse_excluded_urls("health,metrics")
    assert excluded.url_disabled("/health")
    # Render's probe and the frontend's proxy both add a query string.
    assert excluded.url_disabled("/health?probe=1")


def test_prefix_variants_are_also_excluded():
    """The frontend reaches the API as /api/health through the Next.js rewrite.

    Same handler, same 5-second cadence, so matching only the bare path would
    leave half the noise in place.
    """
    excluded = parse_excluded_urls("health,metrics")
    assert excluded.url_disabled("/api/health")


def test_metrics_scrapes_are_excluded():
    """Prometheus/Alloy scrapes every 30-60 s for as long as the app lives."""
    excluded = parse_excluded_urls("health,metrics")
    assert excluded.url_disabled("/metrics")


def test_chat_is_still_traced():
    """The whole point. If this ever fails, the filter has gone too far."""
    excluded = parse_excluded_urls("health,metrics")
    assert not excluded.url_disabled("/chat/stream")
    assert not excluded.url_disabled("/chat")
    assert not excluded.url_disabled("/mcp/status")


def test_send_and_receive_spans_can_be_dropped():
    """Pins the parameter name: a typo here silently does nothing.

    instrument_app() takes exclude_spans as a list of literals; anything else is
    ignored without error, so the noise would quietly return.
    """
    import inspect

    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    params = inspect.signature(FastAPIInstrumentor.instrument_app).parameters
    assert "exclude_spans" in params
    assert "excluded_urls" in params
