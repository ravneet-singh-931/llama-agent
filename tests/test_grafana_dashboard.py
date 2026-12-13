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

    Discovered on the live dashboard: HTTP 5xx read "No data" while everything
    was fine, because a counter with no 5xx samples produces no series and
    `sum(rate(...))` therefore returns an empty result. "No data" and "no
    errors" are the same picture on screen and opposite meanings.

    `or vector(0)` is the standard PromQL idiom for this. The trade-off - a flat
    zero also looks like a dead scrape - is stated in the panel description
    rather than hidden, and is checked here too.
    """
    panel = next(p for p in _dashboard()["panels"] if p["title"] == "HTTP 5xx / sec")
    expr = panel["targets"][0]["expr"]
    assert "or vector(0)" in expr, expr
    assert "scrape" in panel["description"].lower(), (
        "the description must warn that a dead scrape also reads zero"
    )


def test_liveness_panels_are_not_forced_to_zero():
    """Requests/sec must go blank when nothing is scraped.

    Forcing this one to zero would hide a service that stopped being called, or
    a scrape that stopped working. Only the panels where zero IS the healthy
    answer get the `or vector(0)` treatment.
    """
    panel = next(p for p in _dashboard()["panels"] if p["title"] == "Requests / sec")
    assert "or vector(0)" not in panel["targets"][0]["expr"]
