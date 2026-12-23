# Llama Agent

[![CI](https://github.com/ravneet-singh-931/llama-agent/actions/workflows/main.yml/badge.svg)](https://github.com/ravneet-singh-931/llama-agent/actions/workflows/main.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009639.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16+-000000.svg)](https://nextjs.org/)

**A multi-agent assistant with document RAG, explicit guardrails, and an evaluation harness that can say `INCONCLUSIVE`.**

Llama Agent combines a FastAPI service and Next.js 16 UI with five specialist roles—research, coding, writing, planning, and analysis—plus an `@team` orchestrator. It includes hybrid document retrieval with an ONNX reranker, an optional MCP/SSE integration, shared token-budget controls, and an observability stack. The project is designed to show both what its measurements support and where they stop.

**Explore the system:** [Optional hosted topology](https://ravneet-singh-931.github.io/llama-agent/diagram.html) · [Chat and guardrail flow](https://ravneet-singh-931.github.io/llama-agent/chat-stream.html) · [Seven-panel RAG walkthrough](https://ravneet-singh-931.github.io/llama-agent/ragflow.html) · [RAG pipeline overview](https://ravneet-singh-931.github.io/llama-agent/rag-flow.html) · [Architecture notes](ARCHITECTURE.md)

## What it includes

- **Specialist agents:** five focused roles, addressed directly or coordinated by `@team`.
- **Document RAG:** vector and BM25 retrieval, an INT8 ONNX cross-encoder reranker, and a Corrective-RAG verification path. Answers can include source references; a citation is not proof that the cited text entails the claim.
- **LLM guardrails:** shared token tracking, context compaction, rate-aware routing, waits, and retries for provider limits.
- **MCP tools:** an MCP server exposes agent tools over SSE; deployment and access boundaries are described in the architecture and PaaS notes.
- **Observability:** OpenTelemetry traces in Phoenix and Prometheus/Grafana metrics for requests, agents, tokens, guard actions, and spend.

## Measurements, with their scope

These are engineering measurements, not a claim that the system has been benchmarked against other assistants.

### Retrieval: better rank, not more passages found

The no-LLM retrieval eval uses a fixed corpus of six documents and 44 questions, of which 38 are answerable. It measures whether the relevant passage is among the six excerpts passed to the answer model.

| Setup | Relevant passage at rank 1 | In top 6 | MRR | p50 retrieval latency |
|---|---:|---:|---:|---:|
| Vector search | 27/38 | 35/38 | 0.79 | 0.29 s |
| Hybrid + ONNX reranker (deployed) | 31/38 | 35/38 | 0.86 | 1.25 s |

On this small set, reranking moved four more relevant passages to the top position. It did **not** change top-six reachability, and the measured p50 latency increased. This is a ranking result—not evidence of improved generated-answer accuracy. The full comparison, including hybrid-only results and limitations, is in [`docs/RAG_FINDINGS.md`](docs/RAG_FINDINGS.md).

### Evaluation: a low-coverage run is not a score

One historical 60-case nightly reported **35%** because 31 cases were ungraded after the provider quota ran out. Of the 29 cases that ran, 21 passed (**72.4% of attempted cases**); the other eight failed. With only **48.3% coverage**, that run could not support an overall pass rate and is now marked `INCONCLUSIVE`. Coverage handling is category-aware: a modest loss confined to the deliberately-last tail is reported differently from a severe or spread-out loss like this one. This is a lesson about the evaluator, not a current quality score. See [`docs/EVAL_FINDINGS.md`](docs/EVAL_FINDINGS.md).

### Streaming latency: the timer now covers the answer

A controlled 2.0-second stream was recorded by the old middleware as **0.002 s** because timing stopped at the response headers. Timing through the last byte records **2.008 s**. This is a correction to the measurement, not a faster response. The route SLOs and their scope are in [`docs/SLO.md`](docs/SLO.md).

## LLMOps & observability

The saved Grafana capture below shows token throughput, guard actions, and estimated spend. It is a screenshot of selected panels, **not a live dashboard or a performance benchmark**.

![Grafana dashboard capture showing LLM input tokens per minute, guard actions, and estimated spend](docs/screenshots/grafana-llmops.png)

[See the agent latency and failure-rate panels](docs/screenshots/grafana-agents.png).

The Phoenix image is one captured `/chat/stream` trace. The selected `GroqLLM.chat` span includes a tool call and provider-reported token usage; it illustrates trace structure, not an end-to-end RAG benchmark.

![Phoenix trace showing a POST /chat/stream span tree and a GroqLLM.chat span](docs/screenshots/phoenix-llm-span.png)

The checked-in **Compose dashboard definition has 27 panels**; the optional PaaS dashboard is a separate definition with a different panel set. The screenshots show only selected views. See the [Compose dashboard JSON](config/grafana/dashboards/llama-agent.json), [PaaS dashboard JSON](deploy/paas/grafana-dashboard.json), [`docs/SLO.md`](docs/SLO.md), and [`docs/OBSERVABILITY_FINDINGS.md`](docs/OBSERVABILITY_FINDINGS.md) for definitions, alert behavior, and measurement limits. The chat SLO metrics cover real `/chat/stream` traffic, not eval runs; alerts are visible in Prometheus/Grafana, but there is no Alertmanager to page anyone.

## Run locally

**Requirements:** Docker with Compose v2, about 6 GB of free disk, and a [Groq API key](https://console.groq.com/keys).

```bash
git clone https://github.com/ravneet-singh-931/llama-agent
cd llama-agent
mkdir -p secrets
printf '%s' 'gsk_YOUR_GROQ_KEY' > secrets/groq_api_key.txt
python -c "import secrets; print(secrets.token_hex(32))" > secrets/jwt_secret_key.txt
python -c "import secrets; print(secrets.token_hex(16))" > secrets/postgres_password.txt
python -c "import secrets; print(secrets.token_hex(16))" > secrets/grafana_admin_password.txt
docker compose up -d --build
```

Open **http://localhost:3001**, register, upload a document, and ask a question. The first API start downloads and warms the reranker, so it takes longer; follow progress with `docker compose logs -f api`.

Docker Compose is the default, complete local setup. An optional split-platform deployment is documented in [`deploy/paas/README.md`](deploy/paas/README.md); it has different persistence, cold-start, and access-control trade-offs and should not be read as a production-readiness claim.

## Checks and evaluations

```bash
# Unit and integration tests (external MCP tests excluded)
pytest tests/ -q -m "not mcp"

# Fast, offline routing and check fixtures
python -m evals.gate

# Retrieval gate used by CI (no LLM calls; model artifacts may need downloading)
python -m evals.rag_eval retrieval \
  --min-hit6 0.89 --min-hit1 0.75 --min-mrr 0.82 \
  --require-reranker
```

| Check | When | What it establishes |
|---|---|---|
| Offline gate | Every PR | 53 routing decisions and 18 check fixtures; runs without an API key |
| RAG retrieval eval | Every PR | Ranking on the committed sample corpus and a cross-user leak check; no LLM judge |
| 60-case agent eval | Nightly | Answers, rule checks, tool use, and an LLM judge; depends on provider quota and can be inconclusive |

The RAG leak check currently finds **zero cross-user leaks in its fixed test fixture**. That is a useful regression guard, not a penetration test or a universal guarantee. For the dataset, run modes, and reproducibility details, see [`evals/README.md`](evals/README.md) and [`docs/COMMANDS.md`](docs/COMMANDS.md).

## Known boundaries

- **The LLM judge has not been validated against human labels.** A `fabrication_rate` is the judge's flag rate, not a verified fabrication rate. The 13-night drift analysis and its caveats are in [`docs/DRIFT_FINDING.md`](docs/DRIFT_FINDING.md).
- **The RAG set is small and fixed.** Use it as a regression signal for this pipeline, not a comparative benchmark. Retrieval scores do not establish answer quality.
- **Citations are pointers, not entailment checks.** The system can check whether a source is named; it does not prove that the source supports every claim. See [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md).
- **SLO and alerting scope is limited.** The chat SLOs cover `/chat/stream`; eval runs are not included, and alerts are not paged because Alertmanager is not configured. See [`docs/SLO.md`](docs/SLO.md).
- **Some areas remain explicitly incomplete:** migrations have been verified on SQLite, not PostgreSQL; the frontend has no behavior tests across its 34 `.tsx` files; Kubernetes manifests exist, but the deploy path is parked. The evidence and decisions are documented in [`docs/ROADMAP.md`](docs/ROADMAP.md) and [`docs/CLOUD_HARDENING.md`](docs/CLOUD_HARDENING.md).

## Further reading

| Topic | Start here |
|---|---|
| Case studies and evidence | [`docs/CASE_STUDIES.md`](docs/CASE_STUDIES.md), [`docs/BUGS_FOUND.md`](docs/BUGS_FOUND.md) |
| Evaluation design and findings | [`evals/README.md`](evals/README.md), [`docs/EVAL_FINDINGS.md`](docs/EVAL_FINDINGS.md) |
| Retrieval and reranking | [`docs/RAG_FINDINGS.md`](docs/RAG_FINDINGS.md) |
| Tracing, metrics, and alerts | [`docs/OBSERVABILITY_FINDINGS.md`](docs/OBSERVABILITY_FINDINGS.md), [`docs/SLO.md`](docs/SLO.md) |
| Security and tenant boundaries | [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md) |
| Architecture and request path | [`ARCHITECTURE.md`](ARCHITECTURE.md), [`docs/REQUEST_FLOW.md`](docs/REQUEST_FLOW.md) |
| AI assistance and verification | [`HOW_BUILT.md`](HOW_BUILT.md) |
| Documentation index | [`docs/README.md`](docs/README.md) |

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Run the relevant tests for your change, and include the command and scope whenever you add a measurement.

## License

MIT — see [`LICENSE`](LICENSE).
