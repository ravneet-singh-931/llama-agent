# Llama Agent

**A multi-agent assistant with document RAG, quota-aware guardrails, and an evaluation harness that can say `INCONCLUSIVE`.**

Built for engineers who want to inspect how an answer was routed, what retrieval measured, and where a dashboard or score stops being evidence.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Open%20App?style=flat-square&color=18181b&labelColor=09090b)](https://llama-agent-six.vercel.app/) [![CI](https://img.shields.io/badge/CI-GitHub?style=flat-square&color=18181b&labelColor=09090b)](https://github.com) ![App Stack](https://img.shields.io/badge/App%20Stack-Next.js%2016%20%C2%B7%20FastAPI%20%C2%B7%20Python%203.11%2B?style=flat-square&color=18181b&labelColor=09090b) ![Data/RAG](https://img.shields.io/badge/Data%2FRAG-PostgreSQL%20%C2%B7%20Redis%20%C2%B7%20ChromaDB%20%C2%B7%20ONNX?style=flat-square&color=18181b&labelColor=09090b) ![Platform/Ops](https://img.shields.io/badge/Platform%2FOps-Docker%20Compose%20%C2%B7%20MCP%20%C2%B7%20Phoenix%20%C2%B7%20Prometheus%20%2B%20Grafana%20%C2%B7%20Loki?style=flat-square&color=18181b&labelColor=09090b) [![License](https://img.shields.io/badge/License-MIT?style=flat-square&color=18181b&labelColor=09090b)](LICENSE)

**Interactive maps:** [Optional hosted topology](https://ravneet-singh-931.github.io/llama-agent/diagram.html) · [/chat/stream request and guardrail flow](https://ravneet-singh-931.github.io/llama-agent/chat-stream.html) · [Seven-panel RAG walkthrough](https://ravneet-singh-931.github.io/llama-agent/ragflow.html) · [RAG pipeline overview](https://ravneet-singh-931.github.io/llama-agent/rag-flow.html)

The topology map describes the optional split-platform deployment; it is an architecture diagram, not a live health view. Docker Compose is the default local setup.

## What the system includes

- **Five specialist roles** — research, coding, writing, planning, and analysis — coordinated directly or through the `@team` DAG orchestrator.
- **Document RAG** — owner-scoped retrieval, vector/BM25 hybrid search, a CPU INT8 ONNX cross-encoder, and a conditional Corrective-RAG support check.
- **Quota-aware model calls** — context compaction, rate-aware routing, waits, and retries. A shared Redis token window is used when Redis is configured, with a local fallback; provider limits vary by model and account.
- **MCP integration** — an MCP server exposes agent tools over SSE. Its public HTTP transport requires a shared Bearer token, and the API's `/mcp/tools` route also requires a signed-in user; see the deployment and security notes.
- **LLMOps** — OpenTelemetry traces in Phoenix and Prometheus/Grafana metrics for chat, agents, token use, guard actions, retrieval, and spend.

## Architecture and execution flows

### 1. Optional hosted topology

The split-platform recipe places the Next.js frontend on Vercel; FastAPI, the MCP server, and Phoenix on Render; ChromaDB behind an auth gateway on Railway; PostgreSQL on Neon; Redis on Upstash; and managed Prometheus/Grafana/Loki on Grafana Cloud. This is an **optional deployment recipe**, not a statement that every service is currently live or healthy. See [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`deploy/paas/README.md`](deploy/paas/README.md).

**[Llama Agent — Live Hosted Topology Diagram](https://ravneet-singh-931.github.io/llama-agent/diagram.html)**

[![Animated live hosted topology diagram](docs/screenshots/live-topology.gif)](https://ravneet-singh-931.github.io/llama-agent/diagram.html)

### 2. `/chat/stream` and the guardrail path

The Next.js chat uses `/chat/stream`. The API resolves an optional signed-in or guest identity, applies configured token-budget and rate-limit controls, selects the general, specialist, or `@team` path, runs tools as needed, and streams the answer with output-side PII redaction. The separate `POST /mcp/tools` path requires a signed-in caller before connecting to the MCP server over SSE. The MCP SSE service may have a public URL in the optional PaaS recipe, but both `/sse` and `/messages/` require the shared `MCP_AUTH_TOKEN` Bearer credential and are rate limited; UI login is a separate API-side check, not a substitute for protecting that server-to-server secret.

Structural prompt-injection containment is present on both chat paths. The streaming path still lacks the non-blocking detector's audit entry, which is an observability gap rather than the absence of containment. The distinction is documented in [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md).

**[Llama Agent — Chat Stream & Guardrail Flow Diagram](https://ravneet-singh-931.github.io/llama-agent/chat-stream.html)**

[![Animated Chat Stream and guardrail flow](docs/screenshots/chat-stream.gif)](https://ravneet-singh-931.github.io/llama-agent/chat-stream.html)

### 3. Document RAG and corrective checks

Uploads are capped at **10 MB**. When the optimized RAG profile is selected, documents are indexed with owner metadata; queries combine vector and BM25 candidates, use the ONNX cross-encoder when its model is available, and pass up to six labeled excerpts to the answer step. If the optimized profile is disabled or fails during startup, the service can use the simpler keyword-based `SimpleRAG` path; the active path depends on configuration.

Corrective-RAG is conditional: on eligible optimized-RAG answers, the support checker can trigger **one bounded retry**. If support remains uncertain, the answer carries an unverified note rather than claiming a successful correction. Citation validation checks whether the referenced file and chunk appeared in the supplied excerpts; it does **not** establish that the cited text entails the claim. See the [RAG walkthrough](https://ravneet-singh-931.github.io/llama-agent/ragflow.html) and [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md).

**Across seven source-audited views, the walkthrough covers:**
- **Intake and storage:** owner-scoped uploads and LRU-cache intake, startup selection between `OptimizedRAG` and `SimpleRAG`, and owner-scoped ChromaDB writes through the Railway Gateway on the optional PaaS path.
- **Retrieval and grounding:** on the optimized path, `0.7` vector + `0.3` BM25 fusion, INT8 ONNX reranking, up to six excerpts, and one bounded Corrective-RAG retry for eligible answers; citation checks verify file/chunk membership, not semantic support.
- **Operations:** example HTTP `400`/`500`/`503` failure paths, Phoenix OpenTelemetry spans, Prometheus metrics, and Neon chat-history persistence on the optional PaaS path.

**[Llama Agent — Hybrid RAG & Grounding Pipeline Diagram](https://ravneet-singh-931.github.io/llama-agent/rag-flow.html)**

[![Animated Hybrid RAG and grounding pipeline](docs/screenshots/rag-flow.gif)](https://ravneet-singh-931.github.io/llama-agent/rag-flow.html)

## LLMOps and observability

Phoenix receives OpenTelemetry traces for chat requests and model calls. A trace can include prompt and completion attributes, so treat trace data as sensitive. Grafana dashboards expose time-windowed views of token throughput, guard actions, estimated spend, agent latency and outcomes, chat SLOs, and RAG telemetry; the panels are signals to inspect, not guarantees of service quality.

The Compose dashboard defines **27 non-row panels**. Each of the two optional PaaS dashboards defines **31 non-row panels**; these are separate dashboard files, not one 27-panel Grafana Cloud dashboard. Definitions: [Compose dashboard](config/grafana/dashboards/llama-agent.json) · [PaaS API & LLMOps dashboard](deploy/paas/grafana-dashboard.json) · [PaaS showcase dashboard](deploy/paas/grafana-dashboard-showcase.json) · [Prometheus alert rules](config/prometheus/alerts.yml).

### Selected Grafana views

#### 1. API health and request overview

![Grafana API health, chat latency, Redis hit rate, and endpoint traffic](docs/screenshots/observability/01-api-health-and-request-baseline.jpg)

This snapshot combines scrape status, application traffic, 5xx rate, chat p90, time to first answer text (TTFT) p90, Redis hit rate, and endpoint activity. At capture: **0.063 application requests/s**, **0.000 5xx responses/s**, **950 ms chat p90**, **450 ms TTFT p90**, and **74.4% Redis hit rate**.

**Limit:** `UP` confirms the API metrics target was scraped, not that dependencies are healthy. The zero 5xx reading is a selected-window rate, and the query can fall back to zero when its series is absent; check scrape health before interpreting it.

#### 2. LLM spend, token use, and process memory

![Grafana panels for cumulative model spend, process resident memory, and input/output token counts](docs/screenshots/observability/06-estimated-llm-spend-process-memory-and-tokens.jpg)

The capture shows about **$0.0226 estimated cumulative spend**, roughly **13K input / 1K output tokens** in the selected range, and **210 MiB process resident memory** at the last point.

**Limit:** spend is a price-based estimate, token counts cover the selected range (not token-guard enforcement), and resident memory is process RSS rather than total container use. These readings do not establish a complete memory budget or billing total.

#### 3. Document Q&A and RAG retrieval

![Grafana panels for document Q&A responses, retrieval outcomes, cache lookups, retrieval latency, and chunks in context](docs/screenshots/observability/07-document-q-a-traffic-and-retrieval-behavior.jpg)

This view covers Document Q&A HTTP responses, retrieval and cache outcomes, retrieval latency, and the number of chunks placed in answer context. In this capture, the HTTP 200 count is about 6.1; retrieval shows both empty and hit outcomes, with p50/p95 retrieval latency of 5/9.5 ms and p50/p95 context size of 6.5/7.9 chunks.

**Limit:** this is a low-volume snapshot. HTTP 200 does not prove answer quality, a retrieval hit only means an excerpt entered the context (not that it was relevant), and percentiles are unstable with few samples.

> **Reading note:** These are point-in-time captures, not service guarantees. Interpret rates, `increase()` estimates, and percentiles with their time range and sample count; they do not replace route-specific 30-day SLOs. See the [full screenshot guide](docs/observability-dashboard-guide.md) for all 12 captures and details.

A controlled 2.0-second streaming test was recorded by the old middleware as **0.002 s** because it stopped timing at the response headers. Timing through the last byte now records **2.008 s**. This is a correction to the instrument, not a faster response. Chat SLO scope and limitations are in [`docs/SLO.md`](docs/SLO.md); observability findings are in [`docs/OBSERVABILITY_FINDINGS.md`](docs/OBSERVABILITY_FINDINGS.md). The SLO metrics cover real `/chat/stream` traffic, not eval runs, and there is no Alertmanager to page anyone.

## Measured engineering results

These are scoped measurements from committed evaluation data and tests, not a benchmark against other assistants.

### Retrieval ranking: hit@6 is unchanged; the reranker changes order

The no-LLM retrieval evaluation uses six fictional documents for one test user, a separate memo for a second user, and 44 fixed questions (38 answerable). It measures whether a relevant passage appears among the six excerpts supplied to the answer model.

| Setup | Hit@1 | Hit@6 | MRR | p50 retrieval latency |
|---|---:|---:|---:|---:|
| Vector search | 27/38 | 35/38 | 0.79 | 0.29 s |
| Hybrid (vector + BM25) | 28/38 | 35/38 | 0.80 | 0.28 s |
| Hybrid + ONNX reranker | 31/38 | 35/38 | 0.86 | 1.25 s |

All three setups reach **35/38 (92.1%) at hit@6**. The deployed reranker moves four more relevant passages to rank one than vector-only retrieval, but does not improve top-six reachability; p50 latency also increases. This is evidence about ranking on a small regression set, not generated-answer accuracy or a general RAG benchmark. The full result and negative findings are in [`docs/RAG_FINDINGS.md`](docs/RAG_FINDINGS.md).

The hybrid retriever uses **0.7 vector + 0.3 BM25** weighting. The CPU INT8 ONNX reranker uses the `ms-marco-MiniLM-L-6-v2` model. Hybrid-only retrieval was not measurably better than vector search on this corpus.

### Tenant isolation: zero leaks observed in the fixed fixture

The CI retrieval evaluation checks whether results for one test user include the second user's memo and fails if it detects a cross-user leak. It has detected **zero leaks in this fixture**. That is a useful regression check, not proof of isolation against every user, document, or attack.

### Evaluation integrity: 35% was not an overall score

In one historical 60-case nightly, the provider quota ran out: **21 cases passed, 8 failed, and 31 were ungraded**. The raw 21/60 figure was **35%**; among the 29 cases that actually ran, 21/29 passed (**72.4% of attempted cases**). At **48.3% coverage**, the run could not support an overall pass rate and is now reported as `INCONCLUSIVE`.

Coverage handling is category-aware. A modest loss confined to the deliberately-last expensive tail is reported differently from a severe or spread-out loss like this 31-case run; **not every run below 90% coverage is automatically labelled inconclusive**. See [`docs/EVAL_FINDINGS.md`](docs/EVAL_FINDINGS.md).

A separate retrospective analysis of 13 green nightlies found the judge's **fabrication flag rate** rise from **6.88% to 12.93%** (first-four versus last-four-run means), while pass rate stayed roughly flat (**65.0% to 64.2%**). The nightly gate did not catch that trend; it was found by analyzing the series. The judge has not been validated against human labels, and nightly coverage was incomplete, so this is an instrument warning—not a verified increase in application fabrications. Details and caveats: [`docs/DRIFT_FINDING.md`](docs/DRIFT_FINDING.md).

## CI/CD and evaluation harness

The PR/push workflow and the scheduled nightly workflow are separate:

| Check | When | What it covers |
|---|---|---|
| Unit/integration and frontend checks | PR/push workflow | Python pytest (MCP-marked tests excluded; 85% coverage floor), frontend typecheck/lint/build, code-quality and security/secret scans; frontend npm audit is non-gating |
| Offline evaluation gate | Every PR | 53 routing decisions and 18 check fixtures; no model key required |
| RAG retrieval gate | Every PR | Fixed-corpus ranking thresholds and the cross-user leak check; no LLM judge |
| Agent evaluation | Scheduled nightly | 60 cases with rule checks, tool-use checks, and an LLM judge against a live provider |

An unbudgeted 60-case run was measured at about **314,330 input tokens**, above the measured Groq free-tier limit of **200,000 input tokens per day for the fast model**. The current eval runner applies a per-case budget and preflights the selected run (the nightly workflow estimates about **195,500 tokens** for a full run); a depleted provider quota can still refuse or interrupt work. These are provider and evaluation-run limits, not an application-enforced daily cap. Coverage output names absent and partial categories: a loss confined to the deliberately-last expensive tail is reported differently from severe or distributed missing coverage, which can be `INCONCLUSIVE`.

Container publishing and deployment jobs are conditional; a green PR does not by itself mean a new image was deployed. See [the main workflow](.github/workflows/main.yml), [nightly workflow](.github/workflows/nightly-evals.yml), [`evals/README.md`](evals/README.md), and [`docs/COMMANDS.md`](docs/COMMANDS.md).

## Run locally

**Requirements:** Docker with Compose v2 and a [Groq API key](https://console.groq.com/keys) for model responses.

```bash
git clone https://github.com/ravneet-singh-931/llama-agent
cd llama-agent
mkdir -p secrets
printf '%s' 'gsk_YOUR_GROQ_KEY' > secrets/groq_api_key.txt
python -c "import secrets; print(secrets.token_hex(32))" > secrets/jwt_secret_key.txt
python -c "import secrets; print(secrets.token_hex(32))" > secrets/mcp_auth_token.txt
python -c "import secrets; print(secrets.token_hex(16))" > secrets/postgres_password.txt
python -c "import secrets; print(secrets.token_hex(16))" > secrets/grafana_admin_password.txt
docker compose up -d --build
```

Open **http://localhost:3001**, register, upload a document, and ask a question. The Docker image downloads the pinned reranker model during build; the API loads and warms it at startup. Follow progress with `docker compose logs -f api`.

## Deployment modes and repository map

- **Docker Compose:** the complete local stack, including the API, frontend, MCP server, ChromaDB, PostgreSQL, Redis, Prometheus, Grafana, Loki/Promtail, and Phoenix.
- **Optional PaaS:** the split-platform guide has free-tier cold starts, ephemeral original uploads on Render, possible Railway storage charges, and a publicly reachable MCP SSE service protected by a shared Bearer token and request limits. Treat it as a constrained demo recipe, not a production-readiness guarantee; protect and rotate the MCP token on both services.
- **Kubernetes:** manifests remain in the repo; CI deployment jobs are opt-in behind `ENABLE_DEPLOY` and do not run on an ordinary green PR. The PaaS setup uses managed Grafana Cloud/log shipping rather than the Compose Loki/Promtail services.

| Path | Role |
|---|---|
| `api.py` | FastAPI routes, authentication, chat, document and health endpoints |
| `multi_agent.py` | Specialist agents and `@team` orchestration |
| `modules/` | RAG, model/provider guard, storage, security, telemetry and shared services |
| `frontend/` | Next.js chat UI |
| `evals/` | Offline gate, RAG retrieval checks, 60-case agent eval and recordings tooling |
| `config/` | Compose Prometheus/Grafana/Loki configuration and dashboards |
| `k8s/` | Kubernetes manifests; deployment is parked |

## Known limits and further reading

- The LLM judge has not been validated against human labels; judge quality and fabrication fields are instrument readings, not ground truth.
- The RAG corpus is small and fixed; retrieval metrics are regression signals, not external benchmark scores. Citation membership is not semantic entailment.
- The cross-user leak result applies to the committed test fixture, not every possible tenant, document, or attack.
- SLOs apply to `/chat/stream` user traffic; eval subprocesses do not emit those observations, and alerts are not paged.
- Database migrations have been verified on SQLite, not PostgreSQL. The frontend has no behavior tests across its 34 `.tsx` files.

| Topic | Source |
|---|---|
| Longer case studies and the evidence map | [`docs/CASE_STUDIES.md`](docs/CASE_STUDIES.md), [`docs/README.md`](docs/README.md) |
| Retrieval, reranking, caching and RAG limits | [`docs/RAG_FINDINGS.md`](docs/RAG_FINDINGS.md) |
| Eval design, coverage and judge findings | [`evals/README.md`](evals/README.md), [`docs/EVAL_FINDINGS.md`](docs/EVAL_FINDINGS.md), [`docs/DRIFT_FINDING.md`](docs/DRIFT_FINDING.md) |
| Observability, SLOs and alert limits | [`docs/OBSERVABILITY_FINDINGS.md`](docs/OBSERVABILITY_FINDINGS.md), [`docs/SLO.md`](docs/SLO.md) |
| Security and tenant boundaries | [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md) |
| Optional PaaS setup and trade-offs | [`deploy/paas/README.md`](deploy/paas/README.md) |
| AI assistance and verification approach | [`HOW_BUILT.md`](HOW_BUILT.md) |

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). For every new measurement, include the command, dataset or traffic scope, and the limitation that determines what it does not prove.

## License

MIT — see [`LICENSE`](LICENSE).
