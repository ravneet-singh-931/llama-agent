# Environment variables

**Evidence boundary: documentation snapshot 2026-11-10.** The source note says
this list moved from the README on 2026-12-13, a date after this snapshot; that
change and its associated operational claims were not independently verified.
The table is a repository-level reference, not a report of live deployment
values. Check the current code/configuration and target environment before
relying on a variable name, default, or secret path.

**Secrets come in as files, not env values, in Docker Compose and Kubernetes.**
Each `*_FILE` variable names a path under `/run/secrets/`, and `modules/secrets.py`
reads the file's contents. `get_secret("X")` checks `X_FILE` first, then `X`,
then the default — so setting either form works.

## Required to start

| Variable | Description | Default |
|---|---|---|
| `GROQ_API_KEY_FILE` | Path to Groq API key (Docker secret) | `/run/secrets/groq_api_key` |
| `JWT_SECRET_KEY_FILE` | Path to JWT secret (Docker secret). **Required when `ENVIRONMENT=production`** — the app refuses to start without it | `/run/secrets/jwt_secret_key` |
| `DATABASE_URL` | PostgreSQL async connection — **without** a password; it is injected from `POSTGRES_PASSWORD(_FILE)` | `postgresql+asyncpg://postgres@postgres:5432/llama_agent` |
| `POSTGRES_PASSWORD_FILE` / `POSTGRES_PASSWORD` | Postgres password (Docker secret / k8s Secret) | `/run/secrets/postgres_password` |
| `MCP_AUTH_TOKEN_FILE` / `MCP_AUTH_TOKEN` | Shared API-to-MCP Bearer secret. Required for `--transport sse`; in production it must be at least 32 characters. Configure the same random secret on both services | `/run/secrets/mcp_auth_token` in Compose; `app-secrets/mcp-auth-token` in Kubernetes; Render env var |

## Storage and cache

| Variable | Description | Default |
|---|---|---|
| `REDIS_URL` | Redis connection (also the shared fact store) | `redis://redis:6379` |
| `CHROMA_SERVER_URL` | Shared Chroma HTTP endpoint. For Render, use the Railway gateway's public HTTPS URL (the Chroma backend remains private); unset uses local `PersistentClient` for development | unset |
| `CHROMA_SERVER_TOKEN` | Bearer token validated by the Railway Chroma gateway; required for HTTPS remote Chroma | unset |

## Models

| Variable | Description | Default |
|---|---|---|
| `LLM_MODEL_STRONG` | Strong model (agents, one-shot answers, RAG) | `qwen/qwen3.8-27b` |
| `LLM_MODEL_FAST` | Fast model (streaming chat, reformulation, 429 fallback) | `openai/gpt-oss-20b` |
| `LLM_MODEL` | Legacy single-model override, used when the tier vars are unset | — |
| `GROQ_PRICING` | JSON price overrides for cost tracking, e.g. `{"qwen/qwen3.8-27b":{"input":0.2,"output":0.6}}` (USD / 1M tokens) | built-in Groq list prices |
| `GROQ_MODEL_STRONG` / `GROQ_MODEL_FAST` | Per-provider model overrides (OpenAI/Anthropic variants also supported) | provider defaults |
| `LLM_PROVIDER_CHAIN` | **(Cloud point 9)** Ordered providers to try, comma-separated; Groq appended as fallback | `groq` |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | **(Cloud point 9)** Paid provider keys for the multi-provider chain | unset |

## Authentication

| Variable | Description | Default |
|---|---|---|
| `JWT_EXPIRE_MINUTES` / `JWT_REFRESH_EXPIRE_DAYS` | Access / refresh token lifetime | `30` / `7` |
| `ENVIRONMENT` | `development` or `production` | `production` |

## RAG

| Variable | Description | Default |
|---|---|---|
| `USE_OPTIMIZED_RAG` | Hybrid BM25+vector search, reranker, CRAG, semantic cache | `true` (Compose/k8s) |
| `RAG_CONTEXTUAL` / `RAG_SUMMARY_MAX_TOKENS` | Contextual chunk summaries at upload (not measured yet) / their token budget (the fast model reasons first) | `0` / `1024` |
| `RAG_CACHE_MAX_DISTANCE` | Semantic cache: max cosine distance for a repeated question (numbers must also match) | `0.05` |
| `RAG_CRAG` / `RAG_DECOMPOSE` / `RAG_QUERY_REWRITE` | Corrective-RAG answer check / sub-question decomposition / follow-up rewrite | `1` / `0` / `1` |
| `RAG_CRAG_MAX_TOKENS` / `RAG_CRAG_CONTEXT_CHARS` | CRAG check budget (the fast model reasons first) / excerpt characters it sees | `1024` / `12000` |
| `RERANKER_MODEL_DIR` / `RERANKER_THREADS` | ONNX cross-encoder location (set in the image) / onnxruntime threads | `/opt/models/reranker` / `2` |
| `DOC_ANSWER_MAX_TOKENS` | Token budget for a document answer or comparison (min 512) | `2048` |
| `RAG_BM25_TTL` | Seconds before the BM25 keyword index is rebuilt (picks up other replicas' uploads) | `300` |

## Agents

| Variable | Description | Default |
|---|---|---|
| `AGENT_LATENCY_BUDGET` | A **pre-flight check**, not a deadline: the orchestrator refuses to start a step that cannot finish inside it | — |
| `AGENT_STEP_TIMEOUT` | Per-level timeout for `@team` steps. Applied per level, not per future — see finding 21 in [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) | — |
| `AGENT_CRITIQUE` | Run the critic on answers | — |
| `MCP_ALLOWED_HOSTS` | Extra `Host` headers the MCP server accepts, comma-separated. Its DNS-rebinding check returns 421 for any host not listed, before routing, so a missing entry looks like a failed handshake and logs nothing. No subdomain wildcards - list exact hostnames | unset |
| `MCP_SERVER_URL` | MCP agent server base URL (SSE) | `http://mcp-server:8001/sse` (k8s: `http://llama-agent-mcp-server-service:8001/sse`) |
| `MCP_RATE_LIMIT_PER_MINUTE` / `MCP_RATE_LIMIT_PER_HOUR` | Per-client HTTP request ceilings on `/sse` and `/messages/`; Redis-backed when `REDIS_URL` is available, otherwise per-process fallback | `60` / `1000` |

The full agent list — token budgets per specialist, handoff sizes, cache TTLs — is
in [`.env.example`](../.env.example), which annotates variables with the file that
reads each one.

## Observability

| Variable | Description | Default |
|---|---|---|
| `METRICS_SCRAPE_TOKEN` | Bearer token required on `/metrics`. Unset leaves it open (Compose-internal behaviour). Set it on a public URL - the endpoint exposes route names, error rates, agent mix and per-user LLM spend. Also what Grafana Cloud's Metrics Endpoint integration expects: a 401 challenge, not a target that ignores `Authorization`. Basic auth accepted, token in the password field | unset |
| `METRICS_ALLOW_PROXIED` | `1` = serve `/metrics` even through a proxy (off: proxied requests get 404) | `0` |
| `SSL_CN` | Common name for the auto-generated self-signed Nginx cert | `localhost` |
| `PORT` | Port the MCP agent server binds when `--port` is not passed. PaaS platforms inject it; if the container ignores it, the public URL answers nothing. Compose passes `--port` explicitly, so it has no effect there | `8001` |
| `PHOENIX_ENDPOINT` | OTLP/HTTP endpoint traces are sent to. Defaults to the Compose service name, so Compose is unaffected. Point it at a hosted collector when the API runs outside Compose | `http://phoenix:6006/v1/traces` |

## Cloud / deploy flags

Read by `./k8s/deploy.sh`. All default **off** so the local lab works without extra
operators. See [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md).

| Variable | Description | Default |
|---|---|---|
| `CERT_MANAGER` / `ESO_ENABLED` / `OIDC_ENABLED` / `NETWORK_POLICY` | Opt-in operators and policies | `false` |
| `OIDC_ISSUER_URL` / `OAUTH_CLIENT_ID` / `OAUTH_CLIENT_SECRET` | **(Cloud point 2)** OIDC IdP config for oauth2-proxy SSO, in `oauth2-proxy-secret` | unset |

---

## What is NOT read by the app

Three names in `.env.example` configure the **Postgres container**, not the application.
Setting them does not point the app at a different database — only `DATABASE_URL` does.

| Variable | Read by | Note |
|---|---|---|
| `POSTGRES_DB` | `docker-compose.yml` postgres service | the app builds its URL from `DATABASE_URL` |
| `POSTGRES_USER` | `docker-compose.yml` postgres service | same |
| `POSTGRES_PORT` | **nothing** | removed from `.env.example`; the app takes the port from `DATABASE_URL` |

This distinction was invisible until 2026-12-13: all three were commented
`read in: app.py`, and `app.py` had been deleted months earlier with the Streamlit UI.
