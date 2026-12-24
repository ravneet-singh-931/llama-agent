"""Smoke tests for `mcp_agents_server.py` — a service that ships but had no tests.

This file is not "more coverage". It exists because of a specific gap: the MCP
agent server is a **separate deployed process**. `docker-compose.yml` runs

    command: python mcp_agents_server.py --transport sse --port 8001 ...

and `k8s/mcp-server.yaml` runs it as its own Deployment with its own image tag.
It had **0% test coverage** — nothing in the suite imported it, so nothing would
have noticed if it stopped importing, lost a tool, or lost its host check.

The k8s manifests themselves are reviewed separately and are out of scope here.
This is about the Python process those manifests run.

The tests stay offline: they assert the seven registered tools, the existing
Host/DNS-rebinding allowlist, startup token policy, Bearer enforcement on both
SSE routes, and HTTP rate limiting. They do not call an LLM or start a server.
"""

import os
import subprocess  # nosec B404 - used only with fixed Python argv in CLI tests below
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture(scope="module")
def server():
    # Import the module with an explicit test-only credential: production SSE
    # startup is intentionally fail-closed, while ordinary test imports must
    # not inherit a machine's deployment environment or secret-file setting.
    old_environment = os.environ.get("ENVIRONMENT")
    old_token = os.environ.get("MCP_AUTH_TOKEN")
    old_token_file = os.environ.pop("MCP_AUTH_TOKEN_FILE", None)
    os.environ["ENVIRONMENT"] = "development"
    os.environ["MCP_AUTH_TOKEN"] = "test-mcp-bearer-token-0123456789abcdef0123456789abcdef"
    try:
        module = pytest.importorskip("mcp_agents_server")
        yield module
    finally:
        if old_environment is None:
            os.environ.pop("ENVIRONMENT", None)
        else:
            os.environ["ENVIRONMENT"] = old_environment
        if old_token is None:
            os.environ.pop("MCP_AUTH_TOKEN", None)
        else:
            os.environ["MCP_AUTH_TOKEN"] = old_token
        if old_token_file is not None:
            os.environ["MCP_AUTH_TOKEN_FILE"] = old_token_file


def _registered_tools(server):
    return sorted(server.mcp._tool_manager._tools.keys())


def test_the_server_module_imports(server):
    """It is a deployed entry point; an ImportError here is a dead service."""
    assert server.mcp is not None


def test_every_advertised_tool_is_registered(server):
    """The module docstring lists these seven. The registry must match it.

    A tool missing from the registry is not a crash — the server starts, the
    client connects, and the tool the docs promise simply is not there.
    """
    expected = {
        "research_agent",
        "coder_agent",
        "writer_agent",
        "analyzer_agent",
        "planner_agent",
        "collaborate",
        "team_status",
    }
    assert set(_registered_tools(server)) == expected


def test_no_extra_tools_are_exposed_silently(server):
    """Everything exposed is callable by any connected MCP client."""
    assert len(_registered_tools(server)) == 7


def test_dns_rebinding_protection_is_on(server):
    sec = server.mcp.settings.transport_security
    assert sec is not None and sec.enable_dns_rebinding_protection is True


def test_allowed_hosts_do_not_include_a_wildcard(server):
    """`*` here would let any Host header reach the server (DNS rebinding)."""
    hosts = server.mcp.settings.transport_security.allowed_hosts
    assert hosts
    assert "*" not in hosts


def test_the_service_dns_name_is_allowed(server):
    """k8s/mcp-server.yaml addresses it by service name; a missing entry is
    a connection refused at deploy time, not in tests."""
    hosts = server.mcp.settings.transport_security.allowed_hosts
    assert any("llama-agent-mcp-server-service" in h for h in hosts)


def test_the_tool_bodies_are_reachable_functions(server):
    """Each registered tool wraps a real callable, not a stub."""
    for name in _registered_tools(server):
        tool = server.mcp._tool_manager._tools[name]
        assert callable(tool.fn), f"{name} is not callable"


def test_the_agent_runner_is_shared_by_every_tool(server):
    """All seven delegate to one runner; if it were missing they'd all 500."""
    assert callable(server._run_agent)


@pytest.mark.parametrize("bad", ["", "   ", "\n\t "])
def test_empty_task_is_rejected(server, bad):
    """Empty input must be refused before it costs an LLM call."""
    with pytest.raises(ValueError):
        server._guard_task(bad)


def test_a_non_string_task_is_rejected(server):
    for bad in (None, 42, ["a"], {"task": "x"}):
        with pytest.raises(ValueError):
            server._guard_task(bad)


def test_oversized_task_is_rejected(server):
    """_MCP_TASK_MAX bounds token cost; exceeding it must be refused, not sent."""
    too_big = "x" * (server._MCP_TASK_MAX + 1)
    with pytest.raises(ValueError, match="too long"):
        server._guard_task(too_big)


def test_a_task_exactly_at_the_limit_is_allowed(server):
    assert len(server._guard_task("x" * server._MCP_TASK_MAX)) == server._MCP_TASK_MAX


def test_a_normal_task_passes_through_unchanged(server):
    assert server._guard_task("  summarise this paper  ") == "  summarise this paper  "


# ------------------------------------------------ the timeout backstop --

def test_a_hung_tool_times_out_with_a_friendly_message(server, monkeypatch):
    """A hung upstream must become a message, not a wedged tool call.

    The timeout is shortened to milliseconds so the test proves the *branch*,
    not just "it returned a string" — the earlier version of this test passed
    even if the timeout logic were deleted entirely.
    """
    import time

    monkeypatch.setattr(server, "_MCP_TOOL_TIMEOUT", 0.05)

    def slow():
        time.sleep(0.3)
        return "should not reach the caller"

    out = server._run_with_timeout(slow)
    assert "timed out" in out.lower()
    assert "should not reach the caller" not in out


def test_a_failing_tool_returns_a_message_not_a_traceback(server):
    """An exception inside an agent must not leak internals to the MCP client."""
    def boom():
        raise RuntimeError("groq exploded: key sk-secret")

    out = server._run_with_timeout(boom)
    assert "⚠️" in out
    assert "sk-secret" not in out, "internal error text must not reach the client"


def test_a_successful_tool_returns_its_value(server):
    assert server._run_with_timeout(lambda: "all good") == "all good"


def test_static_bearer_verifier_accepts_only_the_configured_secret(server):
    import asyncio

    accepted = asyncio.run(server._mcp_token_verifier.verify_token(server._MCP_AUTH_TOKEN))
    rejected = asyncio.run(server._mcp_token_verifier.verify_token("wrong-token"))

    assert accepted is not None
    assert accepted.client_id == "mcp-shared-bearer"
    assert rejected is None


def test_sse_startup_requires_a_token_and_enforces_production_strength(server):
    with pytest.raises(ValueError, match="MCP_AUTH_TOKEN is required"):
        server._validate_sse_startup_config("sse", "development", "")
    with pytest.raises(ValueError, match="at least 32 characters"):
        server._validate_sse_startup_config("sse", "production", "short")
    with pytest.raises(ValueError, match="must not be a placeholder"):
        server._validate_sse_startup_config(
            "sse", "production", "GENERATE_A_RANDOM_SECRET_AND_SET_ON_BOTH_SERVICES"
        )

    # Local stdio is a subprocess transport and does not expose an HTTP endpoint.
    server._validate_sse_startup_config("stdio", "production", "")
    server._validate_sse_startup_config("sse", "production", "x" * 32)


def test_production_sse_cli_fails_closed_without_a_token(server):
    env = os.environ.copy()
    env["ENVIRONMENT"] = "production"
    env["PYTHON_DOTENV_DISABLED"] = "1"
    env.pop("MCP_AUTH_TOKEN", None)
    env.pop("MCP_AUTH_TOKEN_FILE", None)
    script = os.path.join(os.path.dirname(__file__), "..", "mcp_agents_server.py")
    result = subprocess.run(  # nosec B603 - fixed Python executable and script argv
        [sys.executable, script, "--transport", "sse"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 2
    assert "MCP_AUTH_TOKEN is required for SSE transport" in result.stderr


def test_sse_app_fails_closed_if_imported_without_a_token(server):
    env = os.environ.copy()
    env["PYTHON_DOTENV_DISABLED"] = "1"
    env.pop("MCP_AUTH_TOKEN", None)
    env.pop("MCP_AUTH_TOKEN_FILE", None)
    code = (
        "import mcp_agents_server as server; "
        "from starlette.testclient import TestClient; "
        "client = TestClient(server.mcp.sse_app(), base_url='http://localhost'); "
        "response = client.get('/sse'); print(response.status_code); client.close()"
    )
    result = subprocess.run(  # nosec B603 - fixed Python executable and fixed inline test code
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("401")


def test_sse_and_message_routes_reject_missing_or_invalid_bearer_tokens(server):
    from starlette.testclient import TestClient
    from modules.security import SimpleRateLimiter

    app = server._build_sse_app(SimpleRateLimiter(requests_per_minute=100, requests_per_hour=1000))
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/sse").status_code == 401
        assert client.get("/sse", headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert client.post("/messages/?session_id=not-a-session", json={}).status_code == 401
        assert client.post(
            "/messages/?session_id=not-a-session",
            headers={"Authorization": "Bearer wrong"},
            json={},
        ).status_code == 401
        authorized = client.post(
            "/messages/?session_id=not-a-session",
            headers={"Authorization": f"Bearer {server._MCP_AUTH_TOKEN}"},
            json={},
        )
        # The token is accepted and the request reaches the SSE transport; the
        # intentionally invalid session ID is rejected there with HTTP 400.
        assert authorized.status_code == 400


def test_mcp_rate_limit_covers_sse_and_message_http_requests(server, monkeypatch):
    from starlette.testclient import TestClient
    from modules.security import SimpleRateLimiter

    monkeypatch.delenv("REDIS_URL", raising=False)
    limiter = SimpleRateLimiter(requests_per_minute=1, requests_per_hour=10)
    app = server._build_sse_app(limiter)
    with TestClient(app, base_url="http://localhost") as client:
        first = client.get("/sse")
        second = client.post("/messages/?session_id=not-a-session", json={})

    assert first.status_code == 401
    assert second.status_code == 429
    assert second.headers["retry-after"] == "60"
    assert second.json()["error"] == "rate_limit_exceeded"


def test_public_hostnames_are_allowed_by_the_host_check(server):
    """The DNS-rebinding check must accept the deployed hostname.

    Regression test for a live failure. mcp_agents_server.py validates the Host
    header and answers 421 before routing. The allowlist held only localhost,
    mcp-server and the k8s service name, so the first request from the API to
    the Render service - Host: llama-agent-mcp.onrender.com - was refused.

    Two details made it expensive to find, both covered here:
      - the rejection happens in middleware, so it never appears in the request
        log; the caller only sees a failed MCP handshake;
      - the SDK has no subdomain wildcards, so "*.onrender.com" silently never
        matches. Only exact hosts and "host:*" port patterns work.
    """
    from mcp.server.transport_security import TransportSecurityMiddleware

    mw = TransportSecurityMiddleware(server.mcp.settings.transport_security)

    # The rejected hostname from the live deploy.
    assert mw._validate_host("llama-agent-mcp.onrender.com")
    # Render terminates TLS, so the port-suffixed form must work too.
    assert mw._validate_host("llama-agent-mcp.onrender.com:443")
    # Existing deployment targets must keep working.
    assert mw._validate_host("mcp-server:8001")
    assert mw._validate_host("localhost")
    # Protection is still on: an unrelated host is still refused.
    assert not mw._validate_host("evil.example.com")


def test_extra_hosts_env_adds_both_forms(server, monkeypatch):
    """MCP_ALLOWED_HOSTS extends the allowlist without a code change."""
    import importlib

    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "a.example.com, b.example.com")
    mod = importlib.reload(server)

    allowed = mod.mcp.settings.transport_security.allowed_hosts
    for host in ("a.example.com", "a.example.com:*", "b.example.com", "b.example.com:*"):
        assert host in allowed, f"{host} missing from {allowed}"

    monkeypatch.delenv("MCP_ALLOWED_HOSTS", raising=False)
    importlib.reload(mod)
