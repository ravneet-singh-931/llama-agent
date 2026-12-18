"""The bundled Grafana dashboard must only query metrics that exist.

A dashboard with a typo'd metric name is the worst kind of broken: Grafana draws
an empty panel, no error appears anywhere, and the panel looks like "no traffic
yet" rather than "this query can never return data". On a portfolio dashboard
that is indistinguishable from a service that is not being used.

This check exists because it caught exactly one on the first draft:
`llama_agent_agent_run_seconds` had been written as `llama_agent_run_seconds`,
which parses, renders an empty graph, and never fails.

Reads the metric names straight out of modules/prometheus_metrics.py rather than
keeping a second list here - a list would drift from the source the moment
somebody adds a metric.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "deploy" / "paas" / "grafana-dashboard.json"
METRICS_SRC = ROOT / "modules" / "prometheus_metrics.py"

# prometheus_client appends these; the dashboard legitimately uses the suffixed
# form for histograms (_bucket) and counters (_total).
SUFFIXES = ("_total", "_bucket", "_count", "_sum", "_created")

# Not defined in prometheus_metrics.py: emitted by prometheus_client's own
# process/platform collectors, which the app exposes on every scrape.
BUILTIN = {
    "process_resident_memory_bytes",
    "process_virtual_memory_bytes",
    "process_cpu_seconds_total",
    "process_open_fds",
    "process_max_fds",
    "process_start_time_seconds",
    "python_info",
}


def _declared_metrics() -> set[str]:
    src = METRICS_SRC.read_text(encoding="utf-8")
    names = set(re.findall(r'"(llama_agent_[a-z0-9_]+)"', src))
    for name in list(names):
        for suffix in SUFFIXES:
            if name.endswith(suffix):
                names.add(name[: -len(suffix)])
    return names


def _dashboard() -> dict:
    return json.loads(DASHBOARD.read_text(encoding="utf-8"))


def test_dashboard_json_is_valid_and_has_panels():
    dash = _dashboard()
    assert dash["panels"], "dashboard has no panels"
    assert dash["title"]
    assert dash["uid"]


def test_every_metric_in_every_expression_exists():
    declared = _declared_metrics()
    unknown = []
    for panel in _dashboard()["panels"]:
        for target in panel.get("targets", []):
            expr = target.get("expr", "")
            for name in re.findall(r"\b(llama_agent_[a-z0-9_]+)\b", expr):
                base = name
                for suffix in SUFFIXES:
                    if name.endswith(suffix):
                        base = name[: -len(suffix)]
                        break
                if name not in declared and base not in declared:
                    unknown.append((panel["title"], name))
    assert not unknown, f"dashboard queries metrics that do not exist: {unknown}"


def test_process_metrics_are_only_the_builtins():
    """Guards the exemption list: a real typo must not slip through as 'builtin'."""
    for panel in _dashboard()["panels"]:
        for target in panel.get("targets", []):
            for name in re.findall(r"\b(process_[a-z0-9_]+|python_info)\b", target.get("expr", "")):
                assert name in BUILTIN, f"{name} is not a prometheus_client builtin"


def test_every_panel_explains_itself():
    """A panel without a description is a screenshot, not documentation.

    The descriptions are the part that makes this a portfolio artifact rather
    than a wall of graphs - they say what question each panel answers.
    """
    undocumented = [p["title"] for p in _dashboard()["panels"] if not p.get("description")]
    assert not undocumented, f"panels missing a description: {undocumented}"


def test_dashboard_uses_a_datasource_variable():
    """Hardcoded data source UIDs break on import into another stack."""
    dash = _dashboard()
    names = [v["name"] for v in dash["templating"]["list"]]
    assert "datasource" in names
    for panel in dash["panels"]:
        assert panel["datasource"]["uid"] == "${datasource}"


def test_error_panel_says_zero_rather_than_nothing():
    """A healthy service must not render as 'No data' on the error panel.

    A counter with no 5xx samples produces no series and `sum(rate(...))`
    therefore returns an empty result. Keep the explicit zero fallback, and
    explain that the separate API scrape-health panel is needed to tell zero
    failures from a failed scrape.
    """
    panel = next(p for p in _dashboard()["panels"] if p["title"] == "5xx Rate")
    expr = panel["targets"][0]["expr"]
    assert "or vector(0)" in expr, expr
    assert "scrape" in panel["description"].lower(), (
        "the description must warn that a dead scrape can also read zero"
    )


def test_liveness_panels_are_not_forced_to_zero():
    """Requests/sec must go blank when nothing is scraped.

    Forcing this one to zero would hide a service that stopped being called, or
    a scrape that stopped working. Only the panels where zero IS the healthy
    answer get the `or vector(0)` treatment.
    """
    panel = next(
        p for p in _dashboard()["panels"]
        if p["title"] == "API requests / sec"
    )
    assert "or vector(0)" not in panel["targets"][0]["expr"]


# Panels whose truthful answer before any traffic is 0, not a blank chart.
# A blank panel on a dashboard reads as "the dashboard is broken".
MUST_READ_ZERO = (
    "5xx Rate",
    "RAG grounding & citation events",
)


def test_quiet_panels_read_zero_instead_of_blank():
    """Panels whose healthy quiet state is zero use an explicit zero fallback."""
    panels = {p["title"]: p for p in _dashboard()["panels"]}
    missing = [
        title for title in MUST_READ_ZERO
        if not all("or vector(0)" in t["expr"] for t in panels[title]["targets"])
    ]
    assert not missing, f"panels that render blank instead of 0: {missing}"


def test_liveness_panels_still_go_blank():
    """Traffic/latency and cache-hit panels must not invent a healthy zero."""
    panels = {p["title"]: p for p in _dashboard()["panels"]}
    for title in (
        "API scrape health",
        "API requests / sec",
        "Redis cache hit rate",
        "Chat latency percentiles",
        "Chat p90",
        "TTFT p90",
    ):
        for t in panels[title]["targets"]:
            assert "or vector(0)" not in t["expr"], f"{title} must not fake a zero"


def test_quiet_panel_descriptions_warn_about_the_dead_scrape():
    """If a panel cannot distinguish 'quiet' from 'unscraped', it must say so."""
    panels = {p["title"]: p for p in _dashboard()["panels"]}
    for title in MUST_READ_ZERO:
        desc = panels[title]["description"].lower()
        assert "scrape" in desc or "0 until" in desc or "reads 0" in desc, (
            f"{title} does not explain what a zero means: {desc!r}"
        )


def _panel(title: str) -> dict:
    return next(
        panel for panel in _dashboard()["panels"] if panel["title"] == title
    )


def _thresholds(title: str) -> list[dict]:
    return _panel(title)["fieldConfig"]["defaults"]["thresholds"]["steps"]


def test_api_scrape_health_is_distinct_from_request_volume():
    health = _panel("API scrape health")
    assert health["targets"][0]["expr"] == (
        'max(up{scrape_job="llama-agent-api"}) or max(up{job="llama-agent-api"})'
    )
    assert "does not verify PostgreSQL" in health["description"]
    assert health["fieldConfig"]["defaults"]["noValue"] == "NO SCRAPE DATA"
    assert health["fieldConfig"]["defaults"]["mappings"][0]["options"]["1"]["text"] == "UP"


def test_request_headline_excludes_health_checks_and_uses_neutral_color():
    panel = _panel("API requests / sec")
    expr = panel["targets"][0]["expr"]
    defaults = panel["fieldConfig"]["defaults"]
    assert 'endpoint!="/health"' in expr
    assert "or vector(0)" not in expr
    assert defaults["decimals"] == 3
    assert defaults["color"] == {"mode": "fixed", "fixedColor": "blue"}
    assert panel["options"]["colorMode"] == "value"


def test_stat_card_thresholds_match_health_and_latency_semantics():
    # A quiet service has zero 5xx, which is healthy. Escalate only as errors rise.
    error_steps = _thresholds("5xx Rate")
    assert [step["color"] for step in error_steps] == ["green", "yellow", "red"]
    assert [step["value"] for step in error_steps] == [None, 0.001, 0.01]

    # Lower chat latency is good; the documented 10s/90s response budgets are
    # warning and critical boundaries rather than reversed color semantics.
    chat_steps = _thresholds("Chat p90")
    assert [step["color"] for step in chat_steps] == ["green", "yellow", "red"]
    assert [step["value"] for step in chat_steps] == [None, 10, 90]
    assert _panel("Chat p90")["options"]["colorMode"] == "value"

    first_token_steps = _thresholds("TTFT p90")
    assert [step["color"] for step in first_token_steps] == ["green", "yellow", "red"]
    assert [step["value"] for step in first_token_steps] == [None, 2, 5]
    assert _panel("TTFT p90")["options"]["colorMode"] == "value"


def test_low_volume_rate_tables_show_fractional_requests():
    panels = {p["title"]: p for p in _dashboard()["panels"]}
    for title in ("Request rate by endpoint", "Response codes"):
        assert panels[title]["fieldConfig"]["defaults"]["decimals"] == 3


def test_llm_tokens_show_labeled_counts_without_an_empty_value_row():
    panel = _panel("LLM tokens (selected range)")
    expr = panel["targets"][0]["expr"]
    assert "increase(llama_agent_llm_tokens_total{model!=\"\"}[$__range])" in expr
    assert "rate(llama_agent_llm_tokens_total" not in expr
    assert "or vector(0)" not in expr
    assert panel["targets"][0]["legendFormat"] == "{{kind}}"
    assert panel["fieldConfig"]["defaults"]["unit"] == "short"
    assert panel["fieldConfig"]["defaults"]["decimals"] == 0


def test_llm_spend_shows_model_series_without_an_empty_value_row():
    panel = _panel("LLM spend (USD, cumulative)")
    expr = panel["targets"][0]["expr"]
    assert 'sum by (model)' in expr and 'model!=""' in expr
    assert "or vector(0)" not in expr
    assert panel["targets"][0]["legendFormat"] == "{{model}}"


def test_grounding_panel_shows_event_counts_not_rounded_rates():
    panel = _panel("RAG grounding & citation events")
    expressions = [target["expr"] for target in panel["targets"]]
    assert any(
        "increase(llama_agent_grounding_claims_total[$__range])" in expr
        for expr in expressions
    )
    assert any(
        "increase(llama_agent_citation_failures_total[$__range])" in expr
        for expr in expressions
    )
    assert all("or vector(0)" in expr for expr in expressions)
    assert panel["fieldConfig"]["defaults"]["unit"] == "short"
    assert panel["fieldConfig"]["defaults"]["decimals"] == 0


def test_redis_hit_rate_is_based_on_successful_read_results_only():
    panel = _panel("Redis cache hit rate")
    expr = panel["targets"][0]["expr"]
    assert 'outcome="hit"' in expr
    assert 'outcome=~"hit|miss"' in expr
    assert "outcome=\"error\"" not in expr
    assert "or vector(0)" not in expr
    assert panel["fieldConfig"]["defaults"]["unit"] == "percentunit"
    assert panel["fieldConfig"]["defaults"]["noValue"] == "No Redis reads"
    assert "not the in-process RAG semantic-cache" in panel["description"]


def test_specialist_and_chat_route_panels_match_the_instrumented_labels():
    invocations = _panel("Specialist agent invocation rate")
    outcomes = _panel("Specialist agent outcomes")
    latency = _panel("Specialist agent p90 latency")
    chat_routes = _panel("Chat invocation rate by route")
    chat_latency = _panel("Direct, specialist & @team chat p90")

    assert "llama_agent_agent_run_seconds_count" in invocations["targets"][0]["expr"]
    assert "sum by (agent)" in invocations["targets"][0]["expr"]
    assert outcomes["targets"][0]["expr"] == (
        "sum by (outcome) (rate(llama_agent_agent_run_seconds_count[5m]))"
    )
    assert outcomes["targets"][0]["legendFormat"] == "{{outcome}}"
    assert all(
        label in outcomes["description"]
        for label in ("ok", "failed", "cached", "error", "cancelled")
    )
    assert "sum by (le, agent)" in latency["targets"][0]["expr"]
    for panel in (chat_routes, chat_latency):
        expr = panel["targets"][0]["expr"]
        assert 'route=~"general|agent|team"' in expr
        assert "direct/default" in panel["description"]
        assert "@team" in panel["description"]


def test_mcp_panels_use_bounded_endpoint_metrics_and_name_their_semantics():
    rate = _panel("MCP tool calls by outcome")
    latency = _panel("MCP tool p90 latency by tool")
    assert "llama_agent_mcp_tool_calls_total" in rate["targets"][0]["expr"]
    assert "sum by (outcome)" in rate["targets"][0]["expr"]
    assert "timeout" in rate["description"]
    assert "mcp_error" in rate["description"]
    assert "llama_agent_mcp_tool_call_seconds_bucket" in latency["targets"][0]["expr"]
    assert "outcome!=\"disabled\"" in latency["targets"][0]["expr"]


def test_dashboard_defaults_to_a_recent_capture_window():
    assert _dashboard()["time"] == {"from": "now-6h", "to": "now"}


def test_dashboard_panels_have_explicit_unique_grafana_ids():
    ids = [panel.get("id") for panel in _dashboard()["panels"]]
    assert all(isinstance(panel_id, int) and panel_id > 0 for panel_id in ids)
    assert len(ids) == len(set(ids)), "Grafana panel IDs must be unique on import"
