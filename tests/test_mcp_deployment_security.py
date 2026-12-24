"""Deployment wiring for the MCP Bearer secret and Redis-backed limits."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_render_injects_mcp_auth_secret_into_api_and_server():
    render = _read("render.yaml")
    assert render.count("      - key: MCP_AUTH_TOKEN\n        sync: false") == 2
    assert "Production startup fails if the" in render
    assert "value: production" in render


def test_compose_mounts_one_mcp_auth_secret_into_both_processes():
    compose = _read("docker-compose.yml")
    assert compose.count("MCP_AUTH_TOKEN_FILE=/run/secrets/mcp_auth_token") == 2
    assert "mcp_auth_token:\n    file: ./secrets/mcp_auth_token.txt" in compose
    assert compose.count("      - mcp_auth_token") == 2
    assert "MCP_RATE_LIMIT_PER_MINUTE=${MCP_RATE_LIMIT_PER_MINUTE:-60}" in compose
    assert "MCP_RATE_LIMIT_PER_HOUR=${MCP_RATE_LIMIT_PER_HOUR:-1000}" in compose


def test_kubernetes_shares_auth_secret_and_redis_with_mcp():
    api = _read("k8s/api.yaml")
    mcp = _read("k8s/mcp-server.yaml")
    deploy = _read("k8s/deploy.sh")
    workflow = _read(".github/workflows/main.yml")

    assert "key: mcp-auth-token" in api
    assert "key: mcp-auth-token" in mcp
    assert "key: redis-url" in mcp
    assert "MCP_TOKEN=\"$(read_secret mcp_auth_token.txt true)\"" in deploy
    assert "--from-literal=mcp-auth-token=\"$MCP_TOKEN\"" in deploy
    assert "MCP_AUTH_TOKEN: ${{ secrets.MCP_AUTH_TOKEN }}" in workflow
    assert "--from-literal=mcp-auth-token=\"$MCP_AUTH_TOKEN\"" in workflow
