"""
MCP Server - Exposes Specialized Agents as Tools

This is an MCP (Model Context Protocol) server that makes our 5 specialized
agents available as tools that any MCP client can discover and use.

Agents exposed as tools:
  - research_agent: Gathers and analyzes information
  - coder_agent: Writes, reviews, and debugs code
  - writer_agent: Creates clear, engaging content
  - analyzer_agent: Interprets data and finds patterns
  - planner_agent: Creates actionable plans and strategies
  - collaborate: Runs multiple agents together on a complex task
  - team_status: Shows status of all agents

Run: python mcp_agents_server.py
"""

import hmac
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs):
        return False

load_dotenv()

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from starlette.concurrency import run_in_threadpool

# Import our multi-agent system
from concurrent.futures import ThreadPoolExecutor
import logging
from multi_agent import MultiAgentOrchestrator
from modules.secrets import get_secret
from modules.security import SimpleRateLimiter
from modules.security_hardening import detect_prompt_injection

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger("mcp_agents_server")

# Load GROQ_API_KEY from Docker secret file or env var
_groq_key = get_secret("GROQ_API_KEY", default=os.getenv("GROQ_API_KEY", ""))
if _groq_key:
    os.environ["GROQ_API_KEY"] = _groq_key

def _extra_hosts_env():
    """Allowed Host headers from MCP_ALLOWED_HOSTS, comma-separated.

    Each entry yields the bare host and a "host:*" pattern, because the SDK has
    no subdomain wildcard support - _validate_host does an exact match, then
    looks only for entries ending in ":*" and compares the host prefix. A
    "*.onrender.com" entry would silently never match.

    Exists so a hosted deployment can add its own hostname without a code change:
    a renamed Render service, a custom domain, a tunnel.
    """
    raw = os.getenv("MCP_ALLOWED_HOSTS", "").strip()
    out = []
    for host in (h.strip() for h in raw.split(",")):
        if host:
            out.extend([host, f"{host}:*"])
    return out


# The API and the MCP process share this secret. Read it using the same
# Docker/Kubernetes *_FILE convention as the model keys, but never log it.
_MCP_AUTH_TOKEN = (get_secret("MCP_AUTH_TOKEN", default="") or "").strip()


def _validate_sse_startup_config(transport: str, environment: str, token: str) -> None:
    """Fail closed before starting SSE when its bearer credential is missing.

    Production additionally refuses short tokens. A 32-byte random token encoded
    with ``secrets.token_urlsafe`` is 43 characters and satisfies this floor.
    Stdio is a local subprocess transport and does not use HTTP bearer auth.
    """
    if transport != "sse":
        return
    if not token or not token.strip():
        raise ValueError(
            "MCP_AUTH_TOKEN is required for SSE transport; configure the same "
            "secret on the MCP server and its API client"
        )
    if environment.strip().lower() in {"production", "prod"}:
        normalized = token.strip().lower()
        if len(normalized) < 32:
            raise ValueError(
                "MCP_AUTH_TOKEN must be at least 32 characters in production; "
                "generate a random token and configure it as a secret"
            )
        if any(marker in normalized for marker in ("your_", "generate_", "change_me", "change-me", "placeholder")):
            raise ValueError("MCP_AUTH_TOKEN must not be a placeholder in production")


class _StaticBearerTokenVerifier:
    """Verify the deployment's shared opaque Bearer token in constant time."""

    def __init__(self, expected_token: str):
        self._expected_token = expected_token

    async def verify_token(self, token: str) -> AccessToken | None:
        if not self._expected_token or not hmac.compare_digest(
            token.encode("utf-8"), self._expected_token.encode("utf-8")
        ):
            return None
        return AccessToken(token=token, client_id="mcp-shared-bearer", scopes=[])


# FastMCP's native auth middleware protects both /sse and /messages/. Always
# install the verifier, even when the token is empty: then constructing the app
# through any ASGI entry point still fails closed instead of disabling auth.
# The CLI separately rejects a missing token before starting SSE. There is no
# OAuth issuer/provider here: the invalid-domain issuer is required by the SDK's
# AuthSettings model but is not published because no resource URL/provider is
# configured. The actual credential is the static Bearer token above.
_mcp_token_verifier = _StaticBearerTokenVerifier(_MCP_AUTH_TOKEN)
_mcp_auth_settings = AuthSettings(
    issuer_url="https://llama-agent-mcp.invalid",
    resource_server_url=None,
    required_scopes=[],
)


def _positive_limit_from_env(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


_mcp_rate_limiter = SimpleRateLimiter(
    requests_per_minute=_positive_limit_from_env("MCP_RATE_LIMIT_PER_MINUTE", 60),
    requests_per_hour=_positive_limit_from_env("MCP_RATE_LIMIT_PER_HOUR", 1000),
)


class _MCPRateLimitMiddleware:
    """Throttle MCP HTTP requests by the client address seen by the ASGI app."""

    def __init__(self, app, limiter: SimpleRateLimiter):
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        address = client[0] if client else "unknown"
        limited, message = await run_in_threadpool(
            self.limiter.is_rate_limited, f"mcp:{address}"
        )
        if not limited:
            await self.app(scope, receive, send)
            return

        body = json.dumps({
            "error": "rate_limit_exceeded",
            "message": message or "MCP request rate limit exceeded",
        }).encode("utf-8")
        retry_after = "3600" if "per hour" in message.lower() else "60"
        await send({
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"retry-after", retry_after.encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body})


def _build_sse_app(rate_limiter=None):
    """Compose SDK auth/Host protections with the outer HTTP rate limiter."""
    limiter = _mcp_rate_limiter if rate_limiter is None else rate_limiter
    return _MCPRateLimitMiddleware(mcp.sse_app(), limiter)


# Create the MCP server.
# NOTE: FastMCP auto-enables DNS rebinding protection (Host header validation)
# when constructed with a loopback host. We bind to 0.0.0.0 for Docker, so we
# pass explicit TransportSecuritySettings to keep the protection ON while
# allowing the real Host values that reach this server:
#   - "localhost" / "localhost:*"  -> external clients via Nginx reverse proxy
#   - "mcp-server:*"               -> internal clients on the Docker network
# Without this, Nginx proxies (Host: localhost) get rejected with HTTP 421.
mcp = FastMCP(
    "Llama Agent Multi-Agent Team",
    host="0.0.0.0",
    port=8001,
    auth=_mcp_auth_settings,
    token_verifier=_mcp_token_verifier,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "localhost",
            "localhost:*",
            "127.0.0.1",
            "127.0.0.1:*",
            "[::1]:*",
            "mcp-server",
            "mcp-server:*",
            # Kubernetes service DNS (k8s/mcp-server.yaml)
            "llama-agent-mcp-server-service",
            "llama-agent-mcp-server-service:*",
            # Hosted (Render). Without these the server answers every request with
            # 421 Invalid Host header *before* routing, so the rejection never
            # appears in the request log and the caller only sees a failed
            # handshake. That is exactly how the public MCP service failed after
            # deploy: the API sent Host: llama-agent-mcp.onrender.com and was
            # refused. Overridable, so a rename does not need a code change.
            # Hosted (Render). The SDK has no subdomain wildcards, so the
            # hostname has to be literal: without it every request is refused
            # with 421 before routing, and because that happens in middleware
            # the rejection never appears in the request log - the caller just
            # sees a failed handshake. That is how the public MCP service failed.
            # MCP_ALLOWED_HOSTS adds more at runtime for a rename or a domain.
            "llama-agent-mcp.onrender.com",
            "llama-agent-mcp.onrender.com:*",
            *_extra_hosts_env(),
        ],
        allowed_origins=[
            "http://localhost:*",
            "https://localhost:*",
            "http://127.0.0.1:*",
            "http://mcp-server:*",
        ],
    ),
)

# Fresh orchestrator per call: agent memory / task history must never be
# shared across MCP sessions (multi-tenant isolation). The previous module-level
# singleton leaked one user's task history and "remembered" state to others.
def _orchestrator():
    return MultiAgentOrchestrator()


# ============ INPUT VALIDATION + SAFE EXECUTION (Tier-1 hardening) ============

# Bound task size to contain token cost / abuse; reject empty input.
_MCP_TASK_MAX = int(os.getenv("MCP_TASK_MAX", "10000"))
# Backstop timeout so a hung upstream call can never wedge an MCP tool call.
_MCP_TOOL_TIMEOUT = float(os.getenv("MCP_TOOL_TIMEOUT", "120"))
_tool_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mcp-tool")


def _guard_task(task) -> str:
    """Validate and normalize an incoming task; raise ValueError if invalid."""
    if not isinstance(task, str) or not task.strip():
        raise ValueError("task must be a non-empty string")
    if len(task) > _MCP_TASK_MAX:
        raise ValueError(f"task is too long (max {_MCP_TASK_MAX} characters)")
    return task


def _audit_injection(task: str) -> None:
    """Defense-in-depth: log (do not block) detected injection attempts.

    The agents already delimit untrusted data and scan hand-offs, so this is
    purely an observability signal, matching api.py's audit-only posture.
    """
    if detect_prompt_injection(task):
        _logger.warning("Potential prompt-injection detected in MCP task input")


def _run_with_timeout(func):
    """Run func in a worker thread; return a safe message on timeout/error.

    The submitted task keeps running until the underlying call finishes (the
    Groq SDK has its own timeout), so this is a backstop, not a hard cancel.
    """
    fut = _tool_executor.submit(func)
    try:
        return fut.result(timeout=_MCP_TOOL_TIMEOUT)
    except TimeoutError:
        return ("⚠️ The request timed out. Please try a shorter or simpler task, "
                "or split it into smaller requests.")
    except Exception:
        return "⚠️ The agent could not complete that request right now. Please try again."


def _execute_agent(key: str, task: str) -> str:
    agent = _orchestrator().agents[key]
    result = agent.execute(task)
    return f"**{agent.name}** handled this task:\n\n{result}"


def _run_agent(key: str, task: str) -> str:
    """Execute one agent with validation, injection audit, and safe error masking."""
    try:
        _guard_task(task)
    except ValueError as e:
        return f"⚠️ {e}"
    _audit_injection(task)
    return _run_with_timeout(lambda: _execute_agent(key, task))


def _run_collaborate(task: str) -> str:
    """Run multi-agent collaboration with validation and safe error masking."""
    try:
        _guard_task(task)
    except ValueError as e:
        return f"⚠️ {e}"
    _audit_injection(task)
    return _run_with_timeout(lambda: _orchestrator().collaborate(task))


@mcp.tool()
def research_agent(task: str) -> str:
    """
    Research agent: Gathers and analyzes information on any topic.

    Use this tool when the user needs:
    - In-depth research on a topic
    - Facts, explanations, or "what is" questions
    - Comparisons between concepts
    - Investigating or exploring a subject

    Args:
        task: The research task or question to investigate

    Returns:
        Comprehensive research findings
    """
    return _run_agent("research", task)


@mcp.tool()
def coder_agent(task: str) -> str:
    """
    Coder agent: Writes, reviews, and debugs code in any programming language.

    Use this tool when the user needs:
    - Write code, functions, classes, scripts
    - Debug or fix bugs
    - Code review or refactoring
    - Programming explanations or algorithms
    - API endpoints, database queries, HTML/CSS/JS

    Args:
        task: The coding task (e.g., "write a Python function to sort a list")

    Returns:
        Working code with comments and examples
    """
    return _run_agent("coder", task)


@mcp.tool()
def writer_agent(task: str) -> str:
    """
    Writer agent: Creates clear, engaging written content.

    Use this tool when the user needs:
    - Articles, blog posts, essays
    - Reports, documentation, summaries
    - Creative writing (stories, poems)
    - Professional letters or emails
    - Any content creation task

    Args:
        task: The writing task (e.g., "write a blog post about AI trends")

    Returns:
        Well-structured, engaging content
    """
    return _run_agent("writer", task)


@mcp.tool()
def analyzer_agent(task: str) -> str:
    """
    Analyzer agent: Interprets data and finds patterns and insights.

    Use this tool when the user needs:
    - Data analysis or trend identification
    - Pattern recognition
    - Evaluate pros and cons
    - Assess performance or metrics
    - Break down complex information

    Args:
        task: The analysis task (e.g., "analyze the pros and cons of microservices")

    Returns:
        Thorough analysis with insights and recommendations
    """
    return _run_agent("analyzer", task)


@mcp.tool()
def planner_agent(task: str) -> str:
    """
    Planner agent: Creates actionable plans and strategies.

    Use this tool when the user needs:
    - Project plans or roadmaps
    - Step-by-step guides
    - Strategy or action plans
    - Timeline and milestones
    - How to start something

    Args:
        task: The planning task (e.g., "create a plan to learn Python in 3 months")

    Returns:
        Detailed, actionable plan with steps and timeline
    """
    return _run_agent("planner", task)


@mcp.tool()
def collaborate(task: str) -> str:
    """
    Multi-agent collaboration: Runs multiple specialized agents together on a complex task.

    Use this tool when the user needs:
    - A comprehensive solution combining research, code, and planning
    - A complex project that requires multiple perspectives
    - Something that needs both analysis and content creation

    Args:
        task: The complex task that benefits from multiple agent perspectives

    Returns:
        Combined results from Planner, Research, Coder, Writer, and Analyzer agents
    """
    return _run_collaborate(task)


@mcp.tool()
def team_status() -> str:
    """
    Shows the current status of all agents in the team, including how many tasks each has handled.

    Use this tool when the user asks:
    - "What agents do you have?"
    - "Show team status"
    - "How many tasks has each agent handled?"

    Returns:
        Status of all 5 agents with task counts
    """
    try:
        return _orchestrator().get_team_status()
    except Exception:
        return "⚠️ Could not retrieve team status right now."


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="MCP Agent Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse"],
        default="stdio",
        help="Transport protocol (stdio for subprocess, sse for HTTP server)",
    )
    parser.add_argument(
        "--port",
        type=int,
        # $PORT first: Render, Railway and Fly inject it, and a container that
        # ignores it listens on a port the platform never routes to. Compose
        # passes --port explicitly, so the 8001 default still applies there.
        default=int(os.getenv("PORT", "8001")),
        help="Port for SSE transport (default: $PORT, else 8001)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host for SSE transport (default: 0.0.0.0)",
    )
    args = parser.parse_args()

    if args.transport == "sse":
        try:
            _validate_sse_startup_config(
                args.transport,
                os.getenv("ENVIRONMENT", "development"),
                _MCP_AUTH_TOKEN,
            )
        except ValueError as exc:
            parser.error(str(exc))

    print("=" * 60)
    print("  MCP Agent Server - Starting...")
    print(f"  Agents: Research, Coder, Writer, Analyzer, Planner")
    print(f"  Transport: {args.transport}")
    if args.transport == "sse":
        print(f"  Endpoint: http://{args.host}:{args.port}/sse")
        print(f"  Messages: http://{args.host}:{args.port}/messages/")
    print("=" * 60)

    # SSE uses the SDK app with an outer rate limiter; the SDK's native Bearer
    # middleware and TransportSecuritySettings continue to guard the routes.
    if args.transport == "sse":
        import anyio
        import uvicorn

        mcp.settings.host = args.host
        mcp.settings.port = args.port

        async def _serve_sse():
            config = uvicorn.Config(
                _build_sse_app(),
                host=mcp.settings.host,
                port=mcp.settings.port,
                log_level=mcp.settings.log_level.lower(),
            )
            await uvicorn.Server(config).serve()

        anyio.run(_serve_sse)
    else:
        mcp.run(transport=args.transport)
