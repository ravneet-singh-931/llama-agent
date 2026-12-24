# Llama Agent - Architecture Diagram

## High-Level Architecture (Hosted PaaS)

The overview below describes the optional deployment in `deploy/paas/`, not the
repository's local Docker Compose or Kubernetes topology. It is a provider and
service map, not a live health view. Grafana Cloud supplies managed metrics
and dashboards in this hosted topology.

```mermaid
flowchart LR
    User["User / browser"]
    subgraph Vercel["Vercel"]
        Frontend["Next.js frontend"]
    end
    subgraph Render["Render"]
        API["FastAPI API<br/>REST + WebSocket"]
        Specialists["Five specialist roles<br/>two independent runtimes"]
        MCP["MCP Agent Server<br/>public Bearer-auth SSE · 7 tools"]
        Phoenix["Phoenix tracing<br/>OTLP collector"]
    end
    subgraph Railway["Railway"]
        Gateway["Chroma auth gateway<br/>public bearer-auth entry"]
        Chroma[("ChromaDB<br/>private backend")]
    end
    subgraph Neon["Neon"]
        Postgres[("PostgreSQL<br/>application database")]
    end
    subgraph Upstash["Upstash"]
        Redis[("Redis<br/>shared cache and state")]
    end
    subgraph GrafanaCloud["Grafana Cloud"]
        ManagedMetrics["Managed Prometheus<br/>and Grafana"]
    end
    Groq["Groq API<br/>external inference"]

    User -->|uses| Frontend
    Frontend -->|HTTPS API| API
    API -->|Direct /chat specialist route| Specialists
    API -->|General / RAG calls| Groq
    Specialists -->|Specialist LLM calls| Groq
    API -->|API MCP client · Bearer-auth SSE| MCP
    MCP -->|Exposes roles as MCP tools| Specialists
    API -->|Bearer-auth HTTPS| Gateway
    Gateway -->|Railway private network| Chroma
    API -->|SQL over TLS| Postgres
    API -->|rediss over TLS| Redis
    API -->|OTLP HTTP /v1/traces| Phoenix
    ManagedMetrics -->|HTTPS scrape /metrics| API
```

The Research, Coder, Writer, Analyzer, and Planner are logical roles, not
separate hosted services. FastAPI instantiates its own `MultiAgentOrchestrator`
in the API process for direct `/chat` routing. Separately, the Render MCP
server exposes the five roles as MCP tools (`research_agent`, `coder_agent`,
`writer_agent`, `analyzer_agent`, and `planner_agent`), plus `collaborate` and
`team_status`. When the authenticated `/mcp/tools` route is used, the API's MCP
client connects to the separate server over SSE. Role-tool handlers run in the
MCP process and instantiate their own orchestrator; the agents themselves are
not separate SSE services. The public SSE URL requires a shared Bearer token
on both `/sse` and `/messages/`; the server also applies per-client request
limits and refuses production startup without a strong token. Login on
`/mcp/tools` is an additional API-side check, not a replacement for protecting
the shared secret. This optional integration path is not a hop on every `/chat`
request.

Grafana Cloud supplies managed Prometheus and Grafana; the diagram does not
imply a standalone Prometheus deployment.

The full source-backed, zoomable Archify export is the
[standalone HTML artifact](frontend/public/architecture/hosted-topology.html),
generated from [`hosted-topology.architecture.json`](frontend/public/architecture/hosted-topology.architecture.json).
When the Vercel project is deployed from `frontend/`, the public file is served
at `/architecture/hosted-topology.html`. The GitHub Pages workflow publishes a
diagram-only copy at
[`diagram.html`](https://ravneet-singh-931.github.io/llama-agent/diagram.html)
after its main-branch deployment succeeds. The `/chat/stream` trace is also
published by that workflow at
[`chat-stream.html`](https://ravneet-singh-931.github.io/llama-agent/chat-stream.html)
after the updated main-branch deployment succeeds. The diagram is generated
from the [source-cited Archify workflow](.archify/chat-stream-20261110/chat-stream.workflow.json).
When the Vercel project is deployed from `frontend/`, its public path is
`/architecture/chat-stream.html`. These are not the Vercel app's base URL; no
canonical Vercel domain is configured in this repository.

## Data Flow

### 1. User uploads a document

```mermaid
flowchart LR
    Browser["User's browser"] --> Frontend["Vercel · Next.js"]
    Frontend -->|HTTPS · /documents/upload| API["Render · FastAPI"]
    subgraph RenderDisk["Render instance filesystem"]
        Uploads[("Per-user uploads<br/>ephemeral originals")]
    end
    API -->|temporarily writes original| Uploads
    Uploads -->|read for indexing| API
    API -->|owner-scoped chunks · bearer HTTPS| Gateway["Railway · auth gateway"]
    Gateway -->|private Railway network| Chroma[("ChromaDB<br/>shared vector index")]
```

The API stages the original under `uploads/<user>/` and indexes its chunks in
the shared ChromaDB through the Railway bearer-token gateway. Render's hosted
filesystem is ephemeral: the uploaded originals are not durable across a
restart or redeploy. The indexed chunks and their owner metadata live in the
shared ChromaDB; PostgreSQL is not the document-file store.

### 2. User asks a question

```mermaid
flowchart TB
    Browser["User's browser"] --> Frontend["Vercel · Next.js"]
    Frontend -->|HTTPS chat request| API["Render · FastAPI"]
    API --> Route{"Intent routing"}

    Route -->|Uploaded-document question| RAG["Owner-scoped retrieval"]
    RAG -->|Bearer-auth HTTPS| Gateway["Railway auth gateway"]
    Gateway -->|Private route| Chroma[("ChromaDB")]
    Chroma -->|Relevant chunks| RAG
    RAG -->|Query plus retrieved context| Groq["Groq API"]

    Route -->|Direct specialist /chat path| Orchestrator["FastAPI MultiAgentOrchestrator<br/>in-process roles"]
    Orchestrator -->|One or more specialist calls| Groq
    Route -->|General request| GeneralAgent["General ReAct agent<br/>inside the API process"]
    GeneralAgent -->|LLM calls| Groq

    API -->|/mcp/tools (login) · API MCP client · Bearer-auth SSE| MCP["Render MCP Agent Server<br/>public Bearer-auth SSE · 7 tools"]
    MCP -->|Dispatches tool handler locally| MCPTools["5 role tools + collaborate<br/>+ team_status"]
    MCPTools -->|Specialist LLM calls| Groq
    Groq -->|Tool-agent output| MCPTools
    MCPTools -->|Tool result| MCP
    API -->|Conversation history| Postgres[("Neon PostgreSQL")]
    API -->|Facts, cache, and session state| Redis[("Upstash Redis")]
    Groq -->|Direct chat answer| API
    MCP -->|SSE tool result| API
    API -->|Response| Frontend
    Frontend --> Browser
```

Document questions retrieve only the requesting user's indexed chunks before
calling Groq for an answer. FastAPI routes specialized `/chat` requests through
its own in-process `MultiAgentOrchestrator`; multiple matched specialists can
run concurrently. Separately, a logged-in call to `/mcp/tools` uses the API's
MCP client to connect over SSE to the distinct Render MCP server. The server
exposes `research_agent`, `coder_agent`, `writer_agent`, `analyzer_agent`, and
`planner_agent` as tools, plus `collaborate` and `team_status`. Role-tool
handlers instantiate their own orchestrator and invoke the roles in-process;
SSE connects only the API client and MCP server, not the agents to each other.
The public raw SSE URL requires the shared Bearer secret on both transport
routes and applies rate limits; the API's login check is an additional boundary.
This MCP path is not a hop on every `/chat` request. The API persists conversation
history to PostgreSQL and uses Redis for shared facts and other shared state.

### 3. Observability flow

```mermaid
flowchart LR
    API["Render · instrumented FastAPI"] -->|OTLP HTTP · /v1/traces| Phoenix["Render · Phoenix"]
    Grafana["Grafana Cloud<br/>managed Prometheus + Grafana"] -->|HTTPS scrape · /metrics| API
```

Prometheus is managed inside Grafana Cloud; there is no separately deployed
Prometheus server in this hosted path. Treat Phoenix traces as sensitive because they can include
prompts and completions; its retention is seven days and its SQLite-backed data
is not durable across a service restart.

## Container Communication (Hosted PaaS Services)

This view describes the service-to-service paths in `deploy/paas/`. These are
provider endpoints, not Docker DNS names or host-published container ports;
local Compose networking is called out separately below.

```mermaid
flowchart LR
    subgraph Vercel["Vercel"]
        Frontend["Next.js frontend"]
    end
    subgraph Render["Render"]
        API["FastAPI API"]
        Agents["Five specialist roles<br/>logical roles, two runtimes"]
        MCP["MCP Agent Server<br/>public Bearer-auth SSE · 7 tools"]
        Phoenix["Phoenix tracing<br/>OTLP collector"]
    end
    subgraph Railway["Railway"]
        Gateway["Chroma auth gateway<br/>public HTTPS"]
        Chroma[("ChromaDB<br/>private backend")]
    end
    subgraph Neon["Neon"]
        Postgres[("PostgreSQL")]
    end
    subgraph Upstash["Upstash"]
        Redis[("Redis")]
    end
    subgraph GrafanaCloud["Grafana Cloud"]
        Metrics["Managed Prometheus<br/>and Grafana"]
    end
    Groq["Groq API"]

    Frontend -->|HTTPS API and WebSocket| API
    API -->|SQL over TLS| Postgres
    API -->|rediss over TLS| Redis
    API -->|Bearer-auth HTTPS| Gateway
    Gateway -->|Railway private network| Chroma
    API -->|API MCP client · SSE| MCP
    API -->|OTLP HTTP /v1/traces| Phoenix
    API -->|General / RAG LLM calls| Groq
    API -->|Direct /chat specialist route| Agents
    Agents -->|Specialist LLM calls| Groq
    MCP -->|Exposes 5 specialist roles as tools| Agents
    Metrics -->|HTTPS scrape /metrics| API
```

The Railway gateway validates the bearer token on protected paths, strips it
before forwarding to Chroma over Railway's private network, and leaves only
`/health` unauthenticated. The Render MCP server exposes
`research_agent`, `coder_agent`, `writer_agent`, `analyzer_agent`, and
`planner_agent` as tools, plus `collaborate` and `team_status`. FastAPI's
login-protected `/mcp/tools` route uses the API's MCP client to call those tools
over SSE with the shared Bearer token. The public MCP URL requires that token on
both `/sse` and `/messages/`, applies per-client request limits, and refuses
production startup without a strong token. Tool handlers run in the MCP process
and instantiate their own orchestrator to invoke specialist roles in-process;
SSE connects the API client to the MCP server, not the agent roles to each other.
This is separate from the API's direct `/chat`
orchestration path: both processes instantiate the same logical roles, not one
shared orchestrator. Phoenix receives OTLP HTTP at `/v1/traces`; it is also
unauthenticated, traces can contain prompts and completions, retention is seven
days, and its SQLite data is lost when the service restarts. Grafana Cloud
scrapes the API's HTTPS `/metrics` endpoint (`METRICS_ALLOW_PROXIED=1` in the
Render config).

### Local Docker Compose notes (not the hosted path)

These details apply only to the separate Compose stack and are not arrows in the
hosted diagram above:

- **Next.js is a proxy, not a data client.** It rewrites `/api/:path*` to
  `api:8000` (`frontend/next.config.ts`) and has no database client, so it does
  not connect directly to PostgreSQL, Redis, or Phoenix.
- **Compose has three app entry points.** Nginx publishes `80`/`443`, the
  frontend publishes `3001`, and the API publishes `8000` for direct access
  (`docker-compose.yml`). Observability services bind to loopback. A direct
  request to `host:8000` bypasses Nginx TLS and its `limit_req`, but not the
  API's own rate limiting, security headers, or CORS middleware (`api.py`).
- **The old “100 req/min” and round-robin labels were wrong.** `nginx.conf`
  applies `rate=10r/s` with `burst=20 nodelay` only under `/api/`; `/ws/` and
  `/` have no `limit_req`. Its upstream uses `least_conn` with one active server,
  so it is not currently balancing replicas.

### Shared state (multi-replica safe)

*Moved out of the README, 2026-12-13. The API runs 2+ replicas, so any state inside
one container is invisible to the others.*

The API runs **2+ replicas** behind a load balancer, so any state that lives
only inside one container would be invisible to the others. Two stores are
therefore backed by shared infrastructure:

| State | Shared backend | Fallback (single-replica / degraded) |
|-------|---------------|--------------------------------------|
| **Facts** (`remember` / `recall` / `show facts`) | **Redis** (`REDIS_URL`) — one hash `llama:facts` every replica reads/writes | pod-local JSON file (`memory/fact_memory.json`) when Redis is unreachable |
| **Vector index** (document `search` / `list documents`) | **ChromaDB server** (`CHROMA_SERVER_URL`) — one index shared by every replica | local `PersistentClient` only when no remote URL is configured; a configured remote failure raises |

- `FactMemory` (`modules/memory.py`) connects to Redis on startup; if
  `REDIS_URL` is unset or down it transparently falls back to the JSON file,
  so local dev and the test suite (no Redis) are unaffected.
- `get_vector_store()` (`modules/vector_store.py`) uses `chromadb.HttpClient`
  when `CHROMA_SERVER_URL` is set, adds TLS and a Bearer header for the Railway
  gateway, and raises on remote failure instead of writing to a local split index.
  The Railway gateway validates the header before forwarding to the private Chroma
  service; do not expose the Chroma service directly. With no URL the API uses local
  `PersistentClient` for development.
- The ReAct agent's document/fact tools are rebound at API startup to the
  same shared instances, so the agent and the REST API never diverge.

**Kubernetes:** a `chromadb` Deployment + Service (`k8s/chromadb.yaml`) is
deployed and `CHROMA_SERVER_URL=http://chromadb-service:8000` is set in
`k8s/api.yaml`. **Docker Compose:** a `chromadb` service is included and
`CHROMA_SERVER_URL=http://chromadb:8000` is wired into the `api` service.
Both keep ChromaDB cluster-internal (no published host port).

---

---

## Security Layers (Local Docker Compose)

This diagram describes the local Compose ingress. In the hosted PaaS overview
above, public ingress and TLS are provider-managed; the separate Railway gateway
protects access to the private Chroma backend.

```
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: Network Security                                    │
│ • Nginx rate limiting                                        │
│ • CORS restrictions                                          │
│ • SSL/TLS encryption                                         │
│ • Security headers (CSP, HSTS, X-Frame-Options, etc.)       │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 2: Authentication                                      │
│ • JWT 30min, refresh 7d                                      │
│ • Password hashing (bcrypt)                                  │
│ • API key authentication                                     │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 3: Input Validation                                    │
│ • Pydantic models                                            │
│ • File type checking                                         │
│ • Size limits (10MB)                                         │
│ • SQL injection prevention                                   │
│ • Input screening (audit only)                               │
│ • Brute-force protection (IP + username lockout)             │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 4: Secrets Management                                  │
│ • Docker secrets (mounted as files, never in env or images)  │
│ • No secrets in git                                          │
│ • Environment variables                                      │
└─────────────────────────────────────────────────────────────┘
```

## Why the context limits are what they are

Attention is O(n²) in sequence length: doubling the tokens in a request roughly
quadruples the attention work, and every extra token is billed input on the way
in and re-billed as growing context on every subsequent turn. **Context is the
scarcest and most expensive resource in the system.** That single fact explains
constants that otherwise look arbitrary:

| Limit | Value | What it protects |
|---|---|---|
| `llm_guard.input_budget()` | 6000 tokens | Admission control at the API boundary (`LLM_INPUT_BUDGET`) |
| `AGENT_HANDOFF_CHARS` | 12000 chars | How much one agent may hand to the next in a DAG step |
| `_MAX_READ_CHARS` | 6000 chars | One window of a document read (paged, not truncated) |
| `AGENT_TOOL_RESULT_CHARS` | 4000 chars | A single tool result fed back to the model |
| `_with_context` history clip | 200 chars/msg | **Known too aggressive** - see Section 10 finding |
| `_trim_middle()` | head 60 / tail 40 | Keeps the instruction head and the recent tail (lost-in-the-middle) |

Two consequences worth stating explicitly:

- **RAG exists because of this cost.** Retrieving 4 relevant chunks beats
  pasting the corpus, and the retrieval budget (`_MAX_RESULTS`, top-k) is the
  same trade at a smaller scale.
- **Long documents are paged, not amputated.** `read_uploaded_document` takes
  a `start_char` offset and reports the total, so an agent can walk a 40-page
  PDF instead of silently answering from its first three pages.

## Evaluation tiers (what runs when, and why)

The eval suite is split by what a check *costs*, because that decides where it
can run. A gate that needs an API key cannot block a PR; a check that runs in
0.2 s should never wait for a nightly job.

| Tier | What it covers | Needs | Runs |
|---|---|---|---|
| **Offline gate** (`evals/gate.py`) | 53 routing decisions + 18 check fixtures | nothing (stdlib) | every PR, in the `test` job, < 1 s |
| **RAG retrieval** (`evals/rag_eval.py`) | hit@6 on the committed corpus, cross-user leaks | embedding model, no LLM | every PR |
| **Agent goldens** (`evals/run.py`) | 60 cases: real answers, real judge, tool recall, trajectory | `GROQ_API_KEY` + a judge call per case | nightly (`.github/workflows/nightly-evals.yml`) |

The reason the first tier exists at all: routing and answer checks are pure
functions, and they are where regressions actually hide. Reorder a keyword
group in `modules/routing.py` and "write a blog post" routes to `general` --
the answer is still *plausible*, so only the golden comparison catches it. The
goldens cost minutes and money; the routing half costs nothing. Splitting them
means the cheap half runs on every PR instead of never.

The nightly job's value is the **diff**, not the pass rate. A single run says
"87%"; two runs say "case `write-essay-topic` flipped, coding dropped 8 points,
fabrication up 3%". `compare()` reports exactly that, and exits non-zero only
on a real regression -- a missing baseline or a missing key degrades to a
notice so the job cannot go red for reasons unrelated to the product.

## Scalability

### Current (Single Host, Docker Compose)

```
┌─────────────────────────────────────────────────────────────┐
│                     Single Server                             │
│                                                               │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐           │
│  │postgres │ │  redis  │ │  api    │ │  web    │           │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘           │
│                                                               │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐           │
│  │ nginx   │ │prometheus│ │ grafana │ │ phoenix │           │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘           │
│                                                               │
│  ┌─────────┐ ┌─────────┐                                     │
│  │ frontend│ │ mcp-srv │                                     │
│  └─────────┘ └─────────┘                                     │
└─────────────────────────────────────────────────────────────┘
```

### Future (Multi-Server)

```
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│   Server 1       │  │   Server 2       │  │   Server 3       │
│   (App)          │  │   (Database)     │  │   (Monitoring)   │
│                  │  │                  │  │                  │
│  ┌─────┐ ┌─────┐│  │  ┌─────┐ ┌─────┐│  │  ┌─────┐ ┌─────┐│
│  │ api │ │ web ││  │  │pg   │ │redis││  │  │prom │ │graf ││
│  └─────┘ └─────┘│  │  └─────┘ └─────┘│  │  └─────┘ └─────┘│
└──────────────────┘  └──────────────────┘  └──────────────────┘
         │                     │                     │
         └─────────────────────┼─────────────────────┘
                               │
                        Load Balancer
```

Two things this diagram does not say, both verified against the code:

* **The App server can run more than one `api` replica.** The multi-replica bug this
  diagram used to describe — one replica indexing a document another could not
  search — is fixed: `get_vector_store()` (`modules/vector_store.py:415`) connects to a
  **shared ChromaDB service** over `CHROMA_SERVER_URL` (`docker-compose.yml:175`), so
  every replica reads and writes the same vector index, and the semantic cache lives in
  that same shared collection. Token generations, brute-force state, the token budget
  and WebSocket tickets are all Redis-backed for the same reason. A configured remote
  Chroma failure now raises rather than silently returning a pod-local index. **The
  development fallback is still not replica-safe**: with no `CHROMA_SERVER_URL`, each
  API process uses its own local `PersistentClient`; production replicas must set the
  shared Railway endpoint.
* **Server 2 is one `pg` and one `redis`, with no replication and no failover.** So
  "multi-server" here means *separating concerns*, not *high availability*: if Server 2
  dies, every replica loses its data tier at once. The App tier is horizontally
  scalable; the database tier is still a single point of failure, and this diagram
  shows it that way deliberately.

---

### Why these choices (the reasoning behind the build)

*Moved out of the README, 2026-12-13. These are choices, not accidents — each has a
trade-off attached.*

| Decision | Why | Trade-off |
|---|---|---|
| Stay on the Groq **free tier**, add an LLM guard | Shows rate-limit engineering instead of paying it away | Slower answers under load (waits), team mode can run out of quota |
| Two models: `qwen/qwen3.8-27b` (agents), `openai/gpt-oss-20b` (routing, checks, judge, fallback) | Strong model where quality matters, cheap model for small calls | The fast model is a reasoning model, so small token budgets come back empty (bugs 7, 9) |
| ONNX reranker, **no PyTorch** | ~23 MB model on libraries chromadb already ships; small image | About 1 s extra per query on CPU |
| Rule-based figure check **and** an LLM judge | Each catches what the other misses ([findings](docs/EVAL_FINDINGS.md)) | Number checks can't tell a true figure from a wrong one in a bad source |
| Strict semantic cache | A missed hit costs tokens; a wrong hit is a wrong answer | Fewer cache hits |
| Features off until measured (contextual summaries, query decomposition) | No claims without numbers | Possible gains left on the table |
| Prometheus scrapes **each pod** (headless Service, DNS discovery) | Load-balanced scraping corrupted every API panel | One more Service |
| Immutable `:<git sha>` images rendered by `k8s/apply-app.sh` | One rollout per deploy; `kubectl rollout undo` works | — |
| Nightly, not per-PR, for the 60-case eval | 120+ real model calls cannot gate a pull request; the diff between runs is where the signal is | A regression is found within a day, not within a PR |

---

---

### Tech stack

This inventory describes the local/self-hosted footprint; the optional hosted
PaaS variant is mapped above.

*Moved out of the README, 2026-12-13.*

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 16 |
| **Backend** | FastAPI, Python 3.11, asyncpg |
| **Database** | PostgreSQL 15, Redis 7, ChromaDB |
| **AI/ML** | Groq (`qwen/qwen3.8-27b` strong, `openai/gpt-oss-20b` fast), LlamaIndex, onnxruntime (reranker) |
| **Agents** | Five logical specialist roles; orchestrated in-process by FastAPI and separately exposed as tools by the MCP/SSE server |
| **Observability** | Phoenix (Arize), OpenTelemetry, OpenInference |
| **Monitoring** | Prometheus, Grafana, Loki, Promtail, node-exporter |
| **Infrastructure** | Docker Compose (13 services), Nginx, Kubernetes (k8s/) |
| **Security** | JWT, Docker secrets, rate limiting, brute-force lockout, CSRF, CSP headers, audit logging |

---

---

## Deliberate limits (decisions, not oversights)

These are things this system does **not** do, with the reason. Each was
considered and rejected for a documented constraint - "we don't have X" is an
oversight, "we chose not to have X because Y" is engineering.

| Not implemented | Why not | Revisit when |
|---|---|---|
| **Mid-run replanning** (`_plan_dag` is fixed once planned) | A replan round is an extra strong-tier call. On the free tier `@team` already runs 84-247 s against a 7,000 input-tokens/min cap, so a replan per failed step could exceed the budget entirely. Instead a failed step degrades to a placeholder and the DAG completes. | We move to a paid tier, or a step failing becomes common enough to measure. |
| **Graph checkpointing** (a crashed `@team` run restarts) | Conversation history is persisted (Postgres + Redis), but in-flight DAG state is not. Adopting LangGraph to get `PostgresSaver` would rewrite ~250 working lines and break the OpenInference/Phoenix spans that `InstrumentedGroqClient` exists to preserve. | The 40-line Redis variant (persist `{level, results}` per level) is worth doing before adopting a framework. |
| **SSE, not streamable-http, for the MCP server** | Agent tools (notably `collaborate`) can run for minutes. A streamable-http POST through nginx and the k8s ingress would hit proxy read timeouts and needs resumption support. SSE is the defensible choice for long-running tools. | The MCP SDK drops SSE, or agent tools get fast enough for a request/response model. |
| **No async task queue / webhooks** (`STREAM_MAX_DURATION=300`, `AGENT_LATENCY_BUDGET=180`, `AGENT_STEP_TIMEOUT=150`) | Work is *intended* to be capped at 180 s, inside the 300 s stream ceiling. **It is not: `AGENT_LATENCY_BUDGET` is checked before each DAG level, not as a deadline**, so a level that starts at 179 s can finish past it — `multi_agent.py:1717` records a measured **309 s** `@team` run that exceeded both the budget and the eval's 300 s case timeout. `AGENT_STEP_TIMEOUT` (per level) is the only real bound. A Redis task store + poll + webhook is ~400 lines and a worker process, so the queue is deferred until the budget is enforced as a deadline rather than a pre-flight check. | The budget becomes a real deadline, or a single task legitimately needs more than ~4 minutes of agent work. |
| **No per-tenant enforcement past the token budget** | `llm_guard` counts tokens per subject (Redis-backed, `AGENT_USER_TOKEN_BUDGET`) and refuses over-budget streams, but nothing is billed and nothing is metered per component. On a free tier there is no invoice to protect. | The deployment bills someone, or a shared key is exposed. |
