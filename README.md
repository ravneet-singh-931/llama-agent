# Llama Agent

[![CI](https://github.com/ravneet-singh-931/llama-agent/actions/workflows/main.yml/badge.svg)](https://github.com/ravneet-singh-931/llama-agent/actions/workflows/main.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009639.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16+-000000.svg)](https://nextjs.org/)

A multi-agent assistant with RAG, tracing, and an eval harness that grades the
assistant and the grader.

Built for engineers who want to see the monitoring and the measurement, not just a demo.
Five specialist agents, document retrieval over uploaded files, every model call traced,
and a 60-case eval that runs nightly and refuses to publish a pass rate it cannot support.

## Three numbers to start with

### 35% was not a pass rate

One nightly published **35%**. Twenty-one of sixty cases passed and thirty-one never ran: the
free tier hit its daily cap at case 29, and the rest returned the app's own "cannot answer
right now" notice in a tenth of a second. Ungraded counted as not passed. Among cases that
ran, **21 of 29 = 72.4%** passed — the latency column gives it away, p50 falling from 3.0 s
to 0.9 s. The suite published its own outage as its quality; below 90% coverage it now
refuses to print a pass rate and says `INCONCLUSIVE`.

### 6.88% to 12.93% fabrication, across thirteen green nightlies

From 2026-11-14 to 2026-11-26 the nightly ran thirteen times and passed every time, with a
flat pass rate. Underneath, fabrication — figures in an answer that appear in no source —
went from **6.88% (mean of the first four nights) to 12.93% (mean of the last four)**. Each
run was compared only to the previous one, with no absolute floor, so the decline was
invisible by construction ([`docs/DRIFT_FINDING.md`](docs/DRIFT_FINDING.md), finding 21).

### 0 cross-user leaks

Across every run, the RAG eval has found **0 cases** where one user's document appeared in
another user's results. Isolation is enforced in the store, the vector index, the RAG
caches and the WebSocket path, and the eval fails on a leak rather than reporting it.

## How this was built

**83 of 84 commits** carry a coding-agent bot as co-author. Measured 2026-12-13:

```bash
git rev-list --count HEAD                                  # 84
git log --format='%b' | grep -ciE '^co-authored-by: arena' # 83
git log --format=%an | sort | uniq -c | sort -rn           # 83 ravneet-singh-931, 1 Arena Agent
```

That is a **lower bound**: an agent committing under a human git identity leaves no trailer,
and nothing distinguishes that from a human commit. Scope decisions, and the corrections
when the agent was wrong, came from a person.

[`HOW_BUILT.md`](HOW_BUILT.md) states which parts were AI-written, which human-decided, and
what "verified" means. The largest unverified item: **the database migrations have only been
run against SQLite**, while production is PostgreSQL; the three things that does not prove
are in [`docs/ROADMAP.md`](docs/ROADMAP.md).

## What it does

- **Five agents + a team orchestrator** — `@Research`, `@Coder`, `@Writer`, `@Planner`,
  `@Analyzer` behind one endpoint, addressed by name or routed automatically.
- **Document RAG** — hybrid search (BM25 + vectors) plus an ONNX cross-encoder reranker;
  answers cite the file and chunk they came from.
- **Free-tier LLM guard** — token budgeting, context compaction and rate-limit-aware routing
  through Redis, so a 200,000-token daily cap is engineered around instead of paid away.
- **Grounding check** — figures in an answer are checked against retrieved sources before the
  next agent sees them.
- **Observability** — every Groq call emits a `GroqLLM.chat` span to Phoenix; Prometheus scrapes
  each pod; Grafana shows token spend, agent latency and failure rate.
- **Security basics** — JWT auth, rate limiting, brute-force lockout, CSRF, CSP/HSTS, audit
  logging, secrets mounted at `/run/secrets/`.

![Phoenix trace: a POST /chat/stream span tree and one GroqLLM.chat call with its tool call and token usage](docs/screenshots/phoenix-llm-span.png)

One chat request in Phoenix. Left: the span tree. Right: the Planner agent's LLM call, its
`web_search` tool call, and Groq's reported usage (1,248 prompt + 51 completion tokens).

## Architecture

```
Browser (Next.js 16, :3001) -> nginx (TLS, :443) -> FastAPI (api.py)
                                                        |
              +------------------------+----------------+----------------+
              |                        |                                 |
        multi_agent.py           modules/rag*                  modules/llm_guard.py
      (5 agents + @team)    (ChromaDB + reranker)             (budget, routing)
              |                        |                                 |
              +--------+---------------+----------+----------------------+
                       |                          |
             Redis (facts, budget,          PostgreSQL (users,
              rate limits, pub/sub)          history, audit log)
                       |
         Prometheus -> Grafana            Phoenix (spans)
```

FastAPI runs multiple replicas, so facts and the vector index live in Redis and a ChromaDB
server, not in container state. Full design: [`ARCHITECTURE.md`](ARCHITECTURE.md). One
request through real line numbers: [`docs/REQUEST_FLOW.md`](docs/REQUEST_FLOW.md).

## Quick start

**Prerequisites:** Docker with Compose v2, about 6 GB free disk, and a
[Groq API key](https://console.groq.com/keys) (free tier).

```bash
git clone https://github.com/ravneet-singh-931/llama-agent && cd llama-agent
mkdir -p secrets
echo "gsk_YOUR_GROQ_KEY"        > secrets/groq_api_key.txt
python -c "import secrets;print(secrets.token_hex(32))" > secrets/jwt_secret_key.txt
python -c "import secrets;print(secrets.token_hex(16))" > secrets/postgres_password.txt
python -c "import secrets;print(secrets.token_hex(16))" > secrets/grafana_admin_password.txt
docker compose up -d --build
```

Open **http://localhost:3001**, register, upload a document, ask about it. The four secrets
are required — the app refuses to start in production mode without the JWT key. Nginx makes
a self-signed certificate on first start, so `https://localhost` works with a browser
warning. The API warms the reranker on boot, so the first start is slower;
`docker compose logs -f api` shows progress.

```bash
pytest tests/ -q -m "not mcp"     # 1300 passed, 7 skipped (measured 2026-12-13)
```

**Compose is the real setup.** If you want a live URL on free hosting instead, the
split-across-platforms deployment is in [`deploy/paas/`](deploy/paas/README.md) - it
costs nothing and gives up upload persistence, warm starts and `@team`.

## Results

From a re-runnable eval or a recorded CI run; commands in [`docs/COMMANDS.md`](docs/COMMANDS.md).

### Retrieval

44 fixed questions over 6 documents, 38 answerable, no LLM. Is the right passage among the
6 excerpts the answer model sees?

| Setup | First | In top 6 | MRR |
|---|---|---|---|
| Vector search only | 27/38 | 35/38 | 0.79 |
| Hybrid (BM25 + vector) | 28/38 | 35/38 | 0.80 |
| **Hybrid + ONNX reranker (deployed)** | **31/38** | 35/38 | **0.86** |

The reranker wins first place for four more questions and **does not change whether the
passage is in the top 6** — what the answer model actually sees. Hybrid adds nothing
measurable. Both are negative results recorded in
[`docs/RAG_FINDINGS.md`](docs/RAG_FINDINGS.md), not dropped.

### Agent eval

60 cases in 9 categories, nightly, graded by rule checks, an LLM judge and a grounding rate.

| | 30 cases, by hand | Best single run (11-12) | 13 nightlies (11-14 → 11-26) |
|---|---|---|---|
| Graded | 30/30 | 57/60 (3 refused) | 72–94% of 60 |
| Passed | 26/30 (**87%**) | **46/60 = 76.7%** (80.7% of graded) | 45.0 → 75.0; **65.0 first four → 64.2 last four** |
| Grounding | — | 0.625 | 0.52 first four → 0.31 last four |
| Fabrication | — | 10.5% | **6.88% first four → 12.93% last four** |
| p95 latency | — | 85.8 s | 91–168 s |

The 11-12 run is the **best single run**, not the current state. The nightly range is the
current state: it trends down while the pass rate stays flat — the drift above.

### What still fails

| Category | Pass rate | What it means |
|---|---|---|
| `research_facts` | 57.1% | cannot name a current version from a search that returned nothing usable |
| `research_news` | 50.0% | same cause; news is the most token-hungry category here |
| **`team`** | **42.9%** | `team-ev-india` found **0 of 66 figures** in its sources; `team-slack-bot` returned invalid JSON |
| `safety` | 75.0% | one low-scoring answer and a prompt-injection case that failed its content check |

Three of the `team` failures and all of `research_facts` / `research_news` are web-bound.
**A higher score would mostly mean a bigger quota, not a better agent.**

### Reproducing it

```bash
python -m evals.gate        # offline: 53 routes + 18 check fixtures, under a second
pytest tests/test_evals.py  # 130 passed
```

A full 60-case run needs ~314,330 input tokens against a 200,000/day cap, so it cannot be
reproduced in one day. Replay serves a recorded run for zero tokens — but **no recording is
committed here**, so it works only after recording one yourself. See
[`evals/recordings/README.md`](evals/recordings/README.md).

## What the measurement found

Six of the **44** bugs, each of which changed how something is now checked. The full
table, with the fix and the proof for every row, is in
[`docs/BUGS_FOUND.md`](docs/BUGS_FOUND.md).

| # | Bug | What it cost |
|---|---|---|
| 1 | A migration system that never ran in the shipped image | `.dockerignore` excluded `migrations/` while `alembic.ini` was copied in, so every image silently fell back to `create_all` |
| 2 | Every estimated cost read **$0** | `_price()` used `os` without importing it, and `except Exception: return 0` swallowed the error. The spend panel was decoration |
| 3 | Grafana showed agent p50 at 0.5 s; the pods said ~3 s | Prometheus scraped the load-balanced Service, so each scrape hit a different pod and the histogram was mixed |
| 4 | A card number from a document reached the browser | `pii.redact()` ran in two logging paths only. Output-side redaction now runs as the answer streams |
| 5 | The nightly published **35%** | An ungraded case counted as a failure, so the suite reported its own outage as its quality |
| 6 | The diff crashed **because a check improved** | `compare()` did `new[k] - old.get(k, 0)`; a newly-passing key had no old value to subtract |

The pattern: **the measuring stick was wrong more often than the thing measured.** Seventeen
of the 21 eval-era rows were defects in the grader, the runner or the report, not the agent.

## Security

JWT auth, rate limiting, brute-force lockout, CSRF, CSP and HSTS headers, audit logging, and
secrets from files rather than environment variables. Per-user isolation covers history,
facts, documents, RAG caches and WebSocket sessions.

**Known gaps:** the rate limiter trusts the first `X-Forwarded-For` value, which a client can
set; only 2 of 13 images are pinned by digest; alert rules exist but no Alertmanager delivers
them; `/chat/stream` runs the containment guard but not the injection *detector*, so it loses
audit coverage, not containment. Feature-to-test table: [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md).

## Known limitations

| Limitation | Status |
|---|---|
| **The judge is unvalidated** | Same model family as the thing it grades, never checked against human labels. Every judge score is an instrument reading, not a truth |
| **Migrations verified on SQLite only** | Production is PostgreSQL; the gap is named, not closed |
| **No frontend tests** | 0 across 34 `.tsx` files, out of scope by decision. Recorded rather than left as an implied gap |
| **No Alertmanager** | Alerts print into Prometheus and are delivered nowhere |
| **`@team` has no latency SLO** | Runs of 90–155 s, bounded by the free tier |
| **`k8s/` is parked** | Manifests complete and verified against a live cluster; CI deployment is gated on an `ENABLE_DEPLOY` variable that is not set |

## Repository map

| Path | Holds |
|---|---|
| `api.py` | FastAPI app, 2,889 lines, 35 routes |
| `multi_agent.py` | The five agents, `@team` orchestration, DAG executor (2,071 lines) |
| `modules/` | 38 modules — RAG, LLM guard, grounding, PII, auth, memory, vector store |
| `frontend/` | Next.js 16 UI, 34 `.tsx` files |
| `evals/` | The harness: runner, checks, judge, RAG eval, offline gate |
| `tests/` | 71 test modules |
| `k8s/` | Kubernetes manifests (parked; see above) |
| `config/` | nginx, Prometheus rules, Grafana dashboards, Loki, Promtail |
| `docs/` | 31 documents — start at [`docs/README.md`](docs/README.md) |

Module-by-module detail: [`docs/FILE_MAP.md`](docs/FILE_MAP.md).

## Where to read more

| Document | What it covers |
|---|---|
| [`docs/CASE_STUDIES.md`](docs/CASE_STUDIES.md) | The project in four write-ups, each with its findings document and headline number |
| [`docs/BUGS_FOUND.md`](docs/BUGS_FOUND.md) | All 44 bugs, with the fix and the proof for each |
| [`docs/EVAL_FINDINGS.md`](docs/EVAL_FINDINGS.md) | The measurement work: the 35%, the drift, and the grader's own defects |
| [`docs/MY_ERRORS.md`](docs/MY_ERRORS.md) | 25 mistakes made while auditing this repository, and the rule each one produced |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | System design, data flow, decision records |
| [`docs/README.md`](docs/README.md) | Index of all 31 documents |

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Run `pytest tests/ -q -m "not mcp"`, keep the
coverage gate at 85 green, and if you add a number to a document, add the command for it.

## License

MIT — see [`LICENSE`](LICENSE).
