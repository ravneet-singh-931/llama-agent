# Repository file map

A compact map of the application, tests, deployment configuration, and
supporting documentation. Counts below are filesystem inventories for this
checkout; they are not test results or runtime-health claims. For documentation
and media counts see [`README.md`](README.md); for generated diagrams and image
provenance see [`ARTIFACTS.md`](ARTIFACTS.md).

## Top level

| Path | Purpose |
|---|---|
| `api.py` | FastAPI application, lifecycle, HTTP/WebSocket routes, authentication, chat, documents, and health reporting. |
| `multi_agent.py` | Specialist agents and team orchestration. |
| `llama_agent1.py` | Groq/LLM integration and general-agent streaming path. |
| `mcp_agents_server.py` | MCP server exposing agent tools over authenticated SSE. |
| `frontend/` | Next.js interface and local API proxy configuration. |
| `modules/` | Shared retrieval, agent, security, storage, and observability components. |
| `evals/` | Offline, RAG-retrieval, recorded, and provider-backed evaluation code. |
| `tests/` | Python unit and integration tests. |
| `config/` | Compose Prometheus/Grafana/Loki configuration and dashboards. |
| `k8s/` | Kubernetes manifests and deployment helpers; checked-in manifests do not establish live cluster state. |
| `deploy/paas/` | Optional split-platform deployment recipe and service configuration. |
| `migrations/`, `alembic.ini` | Alembic database migration environment. |
| `docker-compose.yml` | Local stack; the file currently defines 13 services. |
| `docs/` | Findings, operations, reference material, screenshots, charts, and RAG overview. |
| `.archify/` | Tracked workflow sources/builders for generated architecture maps. |

The four application-level Python files listed above are the current top-level
Python modules. The short root README map is in its “Deployment modes and
repository map” section; it is intentionally higher-level than this file.

## `modules/` — 40 Python files

### Retrieval and answering

| File | Role |
|---|---|
| `rag.py` | Baseline in-process document reader, chunker, retrieval, and answer helpers. |
| `rag_optimizations.py` | Optimized retrieval components: hybrid search, reranking, contextual chunking, CRAG, and cache. |
| `advanced_rag.py` | Additional retrieval strategies and tracing helpers. |
| `vector_store.py` | ChromaDB and keyword-store implementations. |
| `doc_answers.py` | Document intent, answer generation, citation checks, and answer-cache behavior. |
| `doc_scope.py` | Owner-scoped adapters and document-query helpers. |
| `doc_identity.py` | Request/guest identity used for document ownership. |
| `citations.py` | Checks citation references against supplied source excerpts. |
| `grounding.py` | Numeric grounding checks. |
| `context_budget.py` | Fits conversation context to a token budget. |
| `llm_guard.py` | Provider-aware token, rate-limit, retry, and downgrade controls. |

### Agents and tools

| File | Role |
|---|---|
| `agent_tools.py` | Tools available to specialist agents, including web and document operations. |
| `web_tools.py` | Web-search provider selection and request handling. |
| `mcp_client.py` | MCP client for the separate agent server. |
| `routing.py` | Keyword/prefix routing to specialist agents. |
| `prompt_rules.py` | Shared prompt rules. |
| `model_tiers.py` | Model tier selection and fallback decisions. |
| `provider_client.py` | Provider-specific client construction and selection. |
| `recording.py` | Recording and replay support for nondeterministic evaluation inputs. |

### Identity, security, and privacy

| File | Role |
|---|---|
| `auth.py` | Password, JWT, API-key, and current-user dependencies. |
| `security.py` | Input/upload validation, filename handling, and rate limiting. |
| `security_hardening.py` | Security headers, brute-force controls, audit logging, and related helpers. |
| `pii.py` | Redacts selected high-risk identifiers before persistence or output. |
| `secrets.py` | Secret-file and environment-variable lookup. |
| `request_context.py` | Request identity propagated through `contextvars`. |
| `silent.py` | Explicit logging/degradation helper for suppressed optional failures. |

### Storage and state

| File | Role |
|---|---|
| `database.py` | SQLAlchemy models and database manager. |
| `database_url.py` | Adapts async database URLs for synchronous SQLAlchemy/psycopg consumers. |
| `database_improvements.py` | Database health and backup helpers. |
| `pg_store.py` | PostgreSQL conversation/message persistence. |
| `redis_store.py` | Optional Redis caching and shared state, with local fallbacks where configured. |
| `memory.py` | Conversation history and remembered facts. |

### Observability and configuration

| File | Role |
|---|---|
| `advanced_monitoring.py` | Alert, cost, business-metric, and SLO helpers. |
| `prometheus_metrics.py` | Prometheus counters, histograms, gauges, and middleware. |
| `monitoring.py` | Application logging and process-level health information. |
| `config.py` | Application configuration loading and validation. |
| `api_utils.py` | Shared API helper functions extracted from `api.py`. |
| `websocket.py` | WebSocket connection management and message handling. |
| `cicd_improvements.py` | Feature-flag and deployment-improvement helpers. |
| `__init__.py` | Package marker. |

## Frontend and tests

The frontend currently has **34 `.tsx` files** and six app routes:

| Route | Page |
|---|---|
| `/` | `frontend/src/app/page.tsx` |
| `/login` | `frontend/src/app/login/page.tsx` |
| `/agents` | `frontend/src/app/agents/page.tsx` |
| `/dashboard` | `frontend/src/app/dashboard/page.tsx` |
| `/documents` | `frontend/src/app/documents/page.tsx` |
| `/settings` | `frontend/src/app/settings/page.tsx` |

No files matching `*.test.*` or `*.spec.*` were found in the frontend scan.
That is a filename-pattern inventory, not proof that UI behavior is never
exercised by another mechanism.

The Python `tests/` directory currently has **80 `test_*.py` files** and 81
Python files total; the additional top-level Python file is `conftest.py`.
`tests/conftest.py` defines the shared app/test fixtures. See
[`RUNNING_TESTS.md`](RUNNING_TESTS.md) for the CI command and the distinction
between collection counts and executed results.

## Configuration and docs

- `config/nginx/` — reverse-proxy and header configuration.
- `config/prometheus/` — scrape and alert rules for the Compose stack.
- `config/grafana/` — provisioned dashboards and datasources.
- `config/loki/`, `config/promtail/` — local log storage and shipping.
- `k8s/` — Kubernetes manifests and deploy helpers; see
  [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) for the recorded checks and
  their scope.
- `deploy/paas/` — optional PaaS definitions and deployment notes.
- `docs/` — the full documentation index is [`README.md`](README.md); generated
  artifact provenance is in [`ARTIFACTS.md`](ARTIFACTS.md).
