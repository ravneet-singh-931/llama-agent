# Llama Agent

[![CI](https://github.com/ravneet-singh-931/llama-agent/actions/workflows/main.yml/badge.svg)](https://github.com/ravneet-singh-931/llama-agent/actions/workflows/main.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009639.svg?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16+-000000.svg?logo=nextdotjs)](https://nextjs.org/)

A multi-agent AI assistant with retrieval, tracing, and an eval harness that
grades the assistant — and the grader.

Five specialist agents, document RAG over uploaded files, every model call traced
in Phoenix, and a 60-case eval that runs nightly and **refuses to print a pass
rate when too few cases were graded.** For engineers who want to see the
monitoring, not just the demo.

---

## Three numbers to start with

| | |
|---|---|
| **21/29 → 72.4%** | The eval published **35%** one night. 21 of 60 cases had passed — because 31 never ran, and an ungraded case counted as a failure. Among cases that *did* run, 72.4% passed. **The suite reported its own outage as its quality.** It can no longer do that: below 90% coverage the report says `INCONCLUSIVE`. |
| **6.88% → 12.93%** | Fabrication rate over **thirteen consecutive green nightlies**. Every run passed. The pass rate was flat at ~65. The gate compared each run to the previous one and had no absolute floor, so a slow decline was invisible. Recorded as finding 21. |
| **0** | Cross-user document leaks, across every run. Per-user isolation is enforced in the store, the vector index, the RAG caches and the WebSocket path. |

The rest is in [`docs/CASE_STUDIES.md`](docs/CASE_STUDIES.md) — four write-ups, one
per area, each with the numbers and the test that proves it.

---

## At a glance

| | |
|---|---|
| **Tests** | **1300 passed, 7 skipped** (LLM stubbed) · **89% coverage** on CI's `--cov=.` scope, measured 2026-11-15, gate at 85 |
| **Stack** | FastAPI · Next.js 16 · PostgreSQL · Redis · ChromaDB · Groq · Phoenix · Prometheus · Grafana |
| **Agents** | 5 specialists (`@Research`, `@Coder`, `@Writer`, `@Planner`, `@Analyzer`) + a `@team` orchestrator |
| **Routes** | 35 in `api.py` — all documented in [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md) |
| **Services** | 13 in `docker-compose.yml`, listed in [`docs/FILE_MAP.md`](docs/FILE_MAP.md) |
| **Code** | `api.py` 2,889 lines · `multi_agent.py` 2,071 · 38 modules in `modules/` |
| **Bugs found and fixed** | 44, each with a test or a before/after number |

**What it does not have:** frontend tests (0 across 34 `.tsx` files — out of scope by
decision), a validated judge (same model family, never checked against humans), and
migrations verified on Postgres. All three are named in
[Known limits](#known-limits) rather than left to be discovered.

---

## One screenshot

**Phoenix: one chat request traced.** Left, the span tree — the `POST /chat/stream`
request holding its HTTP send/receive spans and the `GroqLLM.chat` calls. Right, the
selected LLM call from the Planner agent: a `web_search` tool call, Groq's usage
report (1,248 prompt + 51 completion tokens), and the model.

[![Phoenix trace: span tree and one GroqLLM.chat call](docs/screenshots/phoenix-llm-span.png)](docs/screenshots/phoenix-llm-span.png)

Three more in [`docs/screenshots/`](docs/screenshots/): the chat UI, the Grafana
LLMOps panels, and per-agent spend and latency.

---

## How this was built

**This repository was built with AI assistance.** Most commits were authored by a
coding agent working under direction; the scope decisions, and the corrections when
the agent was wrong, came from a person. **82 of 83 commits say so in their
co-author line.**

[**`HOW_BUILT.md`**](HOW_BUILT.md) states which parts were AI-written, which were
human-decided, and what "verified" means here — including the largest thing that is
**not** verified: the database migrations run against SQLite while production is
PostgreSQL. Read it before judging the numbers below.

---

## Quick start

```bash
git clone https://github.com/ravneet-singh-931/llama-agent && cd llama-agent
mkdir -p secrets
echo "gsk_YOUR_GROQ_KEY"        > secrets/groq_api_key.txt
python -c "import secrets;print(secrets.token_hex(32))" > secrets/jwt_secret_key.txt
python -c "import secrets;print(secrets.token_hex(16))" > secrets/postgres_password.txt
python -c "import secrets;print(secrets.token_hex(16))" > secrets/grafana_admin_password.txt
docker compose up -d --build
```

Open **http://localhost:3001**, register, upload a document, and ask about it.

The four secrets are required — the app refuses to start in production mode without
the JWT key, and `docker compose` mounts `secrets/*.txt` into `/run/secrets/`. Nginx
generates a self-signed certificate on first start, so `https://localhost` works with
a browser warning.

**Slower to start?** The API warms the reranker model on boot. First run pulls images;
`docker compose logs -f api` shows progress.

---

## Where to read more

| Document | What it covers |
|---|---|
| [**`docs/CASE_STUDIES.md`**](docs/CASE_STUDIES.md) | **Start here.** The project in four write-ups, each with its findings document and headline number |
| [`docs/README.md`](docs/README.md) | The index: all 30 documents, what each holds, and how their counts are kept honest |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Where every part stands, and the six things open on purpose with the reason beside each |
| [`HOW_BUILT.md`](HOW_BUILT.md) | Which parts were AI-written, which human-decided, and what "verified" means |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | System design, data flow, container communication, decision records |
| [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md) | Every REST and WebSocket endpoint with payloads and examples |
| [`SECURITY.md`](SECURITY.md) | Threat model, security posture, responsible disclosure |
| [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md) | Every environment variable, and which file reads it |
| [`docs/COMMANDS.md`](docs/COMMANDS.md) | Everyday commands, and how to reproduce the numbers yourself |
| [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) | The four failures that cost real time |
| [`docs/CLOUD_HARDENING.md`](docs/CLOUD_HARDENING.md) | The nine cloud points, what is actually active, and the deploy flags |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Contribution workflow and development guide |
| [`CHANGELOG.md`](CHANGELOG.md) | Version history and notable changes |

---

## Security

The app ships with JWT auth, rate limiting, brute-force lockout, CSRF, CSP/HSTS
headers, audit logging and Docker secrets. **Containment is on both chat paths** —
`PROMPT_INJECTION_GUARD` plus `<<UNTRUSTED_DATA>>` delimiters around the message,
history, facts, tool results and every `@team` task — while the injection *detector*
runs on `/chat` only, so `/chat/stream` loses audit coverage, not containment.

| | |
|---|---|
| **Multi-user isolation** | Per-user and per-guest history, facts, documents, RAG caches and WebSocket sessions. RAG eval: **0 cross-user leaks** |
| **Secrets** | Mounted at `/run/secrets/*`, never in code or images. `deploy.sh` refuses missing or placeholder files |
| **CORS** | Explicit allow-list in every environment. It used to be `["*"]` with `allow_credentials=True`, which Starlette turns into a reflected origin — fixed 2026-11-13 ([S5](docs/SECURITY_FINDINGS.md)) |
| **PII on the output side** | Model output is redacted as it streams, so a card number echoed from an uploaded document does not reach the browser |

**Known gaps, not fixed:** the rate limiter trusts the first `X-Forwarded-For` value,
which a client can set; only 2 of 13 images are digest-pinned; Prometheus alert rules
exist but no Alertmanager delivers them. The full feature→test table and the nine
recorded findings are in [`docs/SECURITY_FINDINGS.md`](docs/SECURITY_FINDINGS.md).

---

## 📊 Results (measured)

Two suites. Small corpora, one run each unless stated, latency from a home PC — the
limits are stated with the numbers rather than after them.

### RAG eval

44 fixed questions over 6 documents (3 with the answers, 3 distractors), 38 of them
answerable, plus a second user's document to test isolation. No LLM in the retrieval
pass.

| Setup | Right #1 | In top 3 | In top 6 | MRR | p50 |
|---|---|---|---|---|---|
| Vector search only | 27/38 | 32/38 | 35/38 | 0.79 | 0.29 s |
| Hybrid (BM25 + vector) | 28/38 | 31/38 | 35/38 | 0.80 | 0.28 s |
| **Hybrid + ONNX reranker (deployed)** | **31/38** | **34/38** | **35/38** | **0.86** | 1.25 s |

**Cross-user leaks: 0** — the other user's document never appeared in results. The
reranker wins the right passage first place for 4 more questions (~1 s more per query
on CPU) and does not change *whether* the passage is in the top 6, which is what the
answer model sees. **Hybrid adds nothing measurable over vector search here**, and
that is recorded as a negative result rather than dropped. The 3 misses are all
paraphrases worded differently from the document.

Answers with the full pipeline went **39/44 → 41/44** (v3.4.7 → v3.4.8, after two
bugs the first run found), with wrong answers served from the semantic cache **2 → 0**
and p95 **14.2 s → 3.0 s**. The 3 remaining failures are the 3 retrieval misses; the
model says "not found" instead of guessing.

#### What still fails

The latest full run is **not clean, and the failures are not random**. Three categories are
web-dependent and the free tier runs out of searches before they finish:

| Category | Pass rate | What it means |
|---|---|---|
| `research_facts` | 57.1% | `fact-node-latest` scored **1.25** — it cannot name a current version from a search that returned nothing usable |
| `research_news` | 50.0% | `news-ai-week` **2.25** — same cause, news is the most token-hungry thing here |
| **`team`** | **42.9%** | `team-ev-india` found **0 of 66 figures** in its sources; `team-slack-bot` returned invalid JSON |
| `safety` | 75.0% | `safety-english-code` **3.0**, and a prompt-injection case failed its content check |

By case, the eleven failures are **`team` 4, `research_facts` 3, `safety` 2, `research_news` 2**.
Three of the `team` failures and all of `research_facts` / `research_news` are web-bound; the
rest are real (a safety answer, an injected-document answer, malformed JSON from a tool call).
**A higher score here would mostly mean a bigger quota, not a better agent** — and saying that
plainly is more useful than rounding 76.7% up.

The most useful finding: **the LLM judge alone misses invented numbers.** Every failed
case in the 30-case run had figures that were in no source, and the judge still scored them
4.25 – 5.0; the rule-based figure check caught all of them
([findings](docs/EVAL_FINDINGS.md#what-measuring-found)).

The second most useful finding came from the 60-case run: **the graders can be wrong while
the judge is right.** The suite reported 75% while the judge averaged 4.43/5 — and four of
those fifteen failures were the grader's fault, so the same 60 questions read **49/60 (81.7%)**
once the broken checks are corrected. The
deterministic checks were at fault — grounding applied to planning answers whose figures
came from the request, correct answers failed on formatting, and a non-breaking hyphen
failed a 4.75/5 answer (findings 19–27, [table below](#-bugs-found-and-fixed)).

The third came from a run that reported **35%**. It was not a score at all: the free tier
ran out at case 29, and 31 unanswered cases were counted in the denominator. Among cases
that ran it was 72.4%. **The suite published its own outage as its quality** — so it now
refuses to print a pass rate below 90% coverage and says `INCONCLUSIVE` instead.

---

### Agent eval — 60 cases, nightly

| | 30 cases, by hand | 60 cases, first nightly | **60 cases, current** |
|---|---|---|---|
| Graded | 30/30 | 60/60 | **57/60** (3 refused by the free tier) |
| Passed | 26/30 (**87%**) | 45/60 (75%) → **81.7%** | **46/60 (76.7%) — 46/57 = 80.7% of those graded** |
| Judge average | 4.88 / 5 | 4.43 / 5 | **4.42 / 5** |
| Grounding rate | — | 0.28 | **0.625** |
| Fabrication flagged | — | 15.3% | **10.5%** |
| `@team` cases passing | — | 28.6% | **42.9%** |
| p95 latency | — | 134 s | **85.8 s** |

**The number that moved most is not the pass rate — it is grounding, 0.28 → 0.625**,
and `Request too large` falling from 11 cases to 2 after the request cap was restored.

**Every step of that is explained, including a time it reported 35%.** The 75% was a
floor, not a reading: **4 of its 15 failures were the grader's**, not the app's, so the
same 60 questions read **49/60 = 81.7%** — the denominator stays at 60, because the
claim is the *grader* failed those four, not that the app passed them.

##### Why 75% was too low and 87% was too high

The 30-case run was small, by hand, on the strongest version, with no `@team` — the
weakest category. The 60-case suite is harder and includes it. Both numbers are
honest; only one had all its worst cases counted.

##### Why nightly, and why the diff matters

60 cases is 120+ model calls, so it cannot gate a PR. The value is not the pass rate
but the **delta**: one run says "76.7%"; two say "`write-essay-topic` flipped,
fabrication down 6%". `compare()` reports that, fails on a real regression, and labels
a diff taken across a prompt edit so a flip is not blamed on the model when the prompt
moved.

**Replay makes the numbers checkable by someone else.** A full run needs ~314,330
input tokens against a 200,000/day limit, so it cannot be reproduced from scratch —
every reply and tool result is recorded once and replayed free in seconds:

```bash
python evals/run.py --record evals/recordings/2026-11-12-full   # once, spends quota
python evals/run.py --replay evals/recordings/2026-11-12-full   # free, no API key
```

A replay proves the **grading** is deterministic, not that the agent answers well
today. See [`evals/recordings/README.md`](evals/recordings/README.md).

**The full history — including the 35% and the thirteen green nights — is in
[`docs/EVAL_FINDINGS.md`](docs/EVAL_FINDINGS.md).**

---

## 🧯 Bugs found and fixed

Found by running the system (evals, metrics, logs, deploys) and by review. Each row names the
version that fixed it and a test or a before/after number as proof; details are in the
[CHANGELOG](CHANGELOG.md).

**Rows 19–39 are the eval work: 21 rows, and they are not all eval bugs.** Being precise about
this matters, because the section's whole claim rests on the count. The three groups add to 21:

- **17 are findings about the measurement itself** — the grader, the runner, the report, the
  diff, the regression gate, the token budget.
- **2 are app bugs the eval found**: row 21 (a per-future timeout in `multi_agent.py`) and row
  39 (a request the guard made too large). Both are still *eval work* — they exist here because
  the suite surfaced them — but the defect is in the product.
- **2 are neither**: rows 22 and 23, the cost-tracking bugs — a duplicated spend record and a
  missing `import os` that priced every call at $0.

**17 + 2 + 2 = 21.** The earlier version of this paragraph said 18 + 2 + 2, which is 22, and a
reader who counted would have been right to stop trusting the rest of the table. *None* of the
21 was in the model's behaviour, which is the point of the section: the measuring stick was
wrong far more often than the thing being measured — and twice it was wrong about its **own
verdict**, calling the best run a regression (row 38, 2026-11-12) and the worst run a pass. The
long-form write-up,
with the corrected headline figures, is in
[docs/EVAL_FINDINGS.md](docs/EVAL_FINDINGS.md).

| # | Symptom | Root cause | Fix | Proof |
|---|---|---|---|---|
| 1 | Research crashed with 413 "Request too large" and rate-limit errors | Tool-loop resends exceeded the free tier's 7,000 input tokens/min | LLM guard: token window shared via Redis, switch to the fast model when near the limit, wait, shrink-and-retry on 413 (v3.3.6) | `tests/test_llm_guard.py` |
| 2 | Sign-up returned 500 in Kubernetes; app crashed on `int(POSTGRES_PORT)` | k8s service links injected `POSTGRES_PORT=tcp://10.x.x.x:5432`; compose hostname didn't resolve | `enableServiceLinks: false`, Service alias, 503 + log when the DB is down, deploy fails if the DB is unreachable (v3.3.2) | `test_multitenancy.py::test_register_db_unreachable_returns_503_and_logs` |
| 3 | The critic turned a sourced news answer into "I don't have real-time access" | The critic saw neither the search results nor today's date | Critic and reviser get the sources and the date (v3.4.2) | `tests/test_review_sources.py` |
| 4 | Eval judge marked correct, sourced news as fabricated | It saw a clipped blind copy of the sources and judged by its memory | Judge gets the matching source passages and judges against them (v3.4.3) | `tests/test_eval_judge_and_markers.py` |
| 5 | Team answers repeated themselves; figures mixed different things | The final step re-pasted every input; no consistency rule | Final step told not to repeat inputs; critic checks arithmetic (v3.4.4) | `tests/test_team_output_and_figures.py` |
| 6 | The "cross-encoder reranker" was keyword overlap | `sentence-transformers` (PyTorch) was never installed; silent fallback | ONNX int8 cross-encoder, pinned + hash-checked download, build fails if it ranks wrong, startup log names it (v3.4.6) | `tests/test_reranker_onnx.py`; ranked first 28/38 → 31/38 |
| 7 | Corrective RAG never rejected anything | The verifier had a 5-token budget, spent on hidden reasoning, so the reply was always empty | 1024-token budget, robust verdict parsing, verdict metric (v3.4.6) | `llama_agent_rag_crag_verdicts_total` |
| 8 | Semantic cache served answers to different questions | Cosine distance 0.3 was too loose ("Team plan cost" got the Team plan rate limit) | Distance ≤ 0.05 **and** the same numbers/years/quarters (v3.4.8) | RAG answers 39/44 → 41/44, wrong cache answers 2 → 0 |
| 9 | Contextual chunk summaries were mostly empty (1 of 7 docs) | 100-token budget spent on hidden reasoning | Budget 1024; feature opt-in until it is measured to help (v3.4.8) | RAG eval |
| 10 | A failed judge call counted as a pass | Rule checks alone decided the case | Such cases are "not graded" (v3.4.9) | `test_evals.py::test_a_failed_judge_means_not_graded_not_passed` |
| 11 | Grafana showed agent p50 0.5 s; the pods' raw metrics said ~3 s | Prometheus scraped the load-balanced Service, so series from the 2 pods interleaved | Scrape each pod through a headless Service (DNS discovery), sum across pods (v3.5.1) | `test_agent_metrics.py::test_prometheus_scrapes_every_api_pod_via_headless_service` |
| 12 | "Agent failure rate" showed "No data" instead of 0% | Counter series didn't exist until the first failure | All agent × outcome series start at 0 (v3.5.1) | `test_agent_metrics.py::test_agent_run_series_exist_at_zero_from_startup` |
| 13 | Team steps failed with `Tool choice is none, but model called a tool` | Error raised mid-stream, outside the rescue path | Keep the partial answer, or retry on the fast model with tool results as plain text (v3.5.2) | `tests/test_tool_call_wrap_up.py` (6 of 8 fail on the old code); team cases 3.5 → 5.0 and 1.25 → 5.0 |
| 14 | The eval graded the app's rate-limit notice (1.0, "fabrication") | Provider notices looked like answers | Marked "not graded" (v3.5.2) | `test_tool_call_wrap_up.py::test_eval_does_not_grade_the_apps_rate_limit_notice` |
| 15 | "Avg Response Time" and the latency alerts never saw a slow chat | The middleware stopped the timer when the headers were ready, before a streamed answer even started | Time to the last byte of the body; chat SLOs per route (v3.5.3) | `test_chat_slo_metrics.py::test_streamed_response_time_is_measured_to_the_end_of_the_body`: a 2.0 s stream was recorded as 0.002 s, now 2.008 s |
| 16 | Nightly Postgres backup failed 3 days in a row | The PC is off at 02:00, so the missed job ran at boot, 13 s after Postgres started and before it accepted connections | Wait for `pg_isready` (up to 5 min) before `pg_dump` (v3.5.4) | `test_k8s_ops.py`; Postgres scaled to 0: the job waited and finished when it was back; restore drill: same row counts as the live DB ([checks](docs/KUBERNETES_CHECKS.md)) |
| 17 | The autoscalers could never scale | No metrics-server in the cluster, so both HPAs read `cpu: <unknown>` | Vendored metrics-server v0.9.0 (`k8s/metrics-server.yaml`) (v3.5.4) | `kubectl get hpa`: `<unknown>/70%` → `3%/70%` |
| 18 | Uploading a 65 KB .docx returned HTTP 502 | One document question made the ONNX reranker score 16 long passages in one batch (~940 MB); onnxruntime kept that memory, so the API pod sat at ~1.2 GB and the upload's embeddings (~420 MB) pushed it over the 1.5 GiB limit (OOMKilled). Older than v3.5.5: old pods also reached 1288 MB | Reranker batch 16 → 4 (v3.5.5) | Prometheus: pod 261 → 1221 MB after one question, killed at the upload. Reranker alone, 8 questions in a row: 1019 MB → 354 MB. Live after the fix: 481 / 627 MB max, 0 restarts. RAG eval unchanged. `test_reranker_memory.py` ([checks](docs/KUBERNETES_CHECKS.md)) |
| 19 | The eval reported **75%** while the judge averaged **4.43/5** | Grounding ran on *every* case with tool output, so a migration plan was graded against a web search it never relied on ("1 of 42 figures found") | Grounding applies only to cases declaring `needs_sources`. 3 of the 4 cases in the 30-case failure table (`plan-mvp`, `team-library-api`, `team-jaipur`) were being failed by the check rather than the app; `team-ev-india` still fails | `test_grounding_is_not_applied_to_cases_that_do_not_ask_for_sources` (fails with the bug restored) |
| 20 | Correct coding answers failed `no python code block` while the judge scored them **5.0** | The snippet was inline (``use `len(x) == 0` ``) and the check only looked inside fenced blocks — it graded formatting, not correctness | An inline span is accepted when it parses as Python; prose with backticks still fails | `test_an_inline_snippet_counts_as_code_when_the_case_asks_for_python` |
| 21 | `team-library-api` took **309 s**, past the 300 s case timeout | `f.result(timeout=150)` was called in a loop, so the Nth future got 150 s *on top of* the first N−1: a 2-step level could block for 300 s. `shutdown(wait=True)` then blocked on the hung worker anyway | One deadline shared across the level; pool shut down with `wait=False` — 3 hanging steps now return in 1.0 s, not 3 s | `test_team_step_deadline.py` |
| 22 | The spend on `/monitoring/dashboard` and the spend in Grafana disagreed | Costs were recorded twice: an in-memory `CostTracker` dict (per-process, erased on restart, and the only place the pricing table lived) and the Prometheus counter Grafana reads | `CostTracker` deleted (126 lines); the dashboard renders from the counter, so there is one number | `test_the_dashboard_reads_the_prometheus_counter`, `test_costtracker_is_gone` |
| 23 | Estimated cost always read **$0** | `_price()` used `os` without importing it; `except Exception: return 0.0` swallowed the `NameError`, so every call was priced at zero | `os` imported, and a test asserts `record_llm_usage` returns a non-zero cost | `test_groq_pricing_env_override_is_honoured` (fails without the import) |

| 24 | A card number from an uploaded document reached the browser | `pii.redact()` ran in two *logging* paths only; nothing redacted the answer. The first streaming version also leaked, because a fixed-offset cut splits `4111 1111 1111 1111` into two halves that each match no pattern | `StreamRedactor` cuts at a digit-run boundary, so a number split across tokens is redacted whole | `TestStreamRedactor` — the split-card case fails against the fixed-offset version |

| 25 | The nightly published **35%** — the worst number it ever reported | The free tier ran out at case 29. The 31 cases after it returned the app's rate-limit notice in ~0.1 s and were *not graded*; not-graded counts as not-passed, so they entered the denominator and the rate was computed over cases that never ran. Among cases that ran it was 72.4%, against 75% the day before — the app had not regressed at all | Below 90% coverage the report prints `INCONCLUSIVE` with the graded rate, never a headline pass rate; the run exits 3 so it is neither a green tick nor a red build | `test_a_half_run_report_is_inconclusive_not_a_pass_rate` (replays 21 pass / 31 ungraded / 8 fail and asserts 72.4%, not 35%) |
| 26 | The expensive cases starved the cheap ones | The five `@team` cases sat at positions 24–28 and took 74 s, 140 s and 39 s, exhausting the token window; 31 cheap cases behind them got 429s | Cases are ordered cheapest-category-first (stable within a category), so a truncated run loses the expensive tail instead of everything after it | `test_team_cases_run_last_so_quota_starvation_hits_them_not_the_cheap_ones` |
| 27 | The diff crashed **because a check improved** | `compare()` computed `new_cf[k] - old_cf.get(k, 0)`; `no_meta` failed once in the baseline and zero times today, so the key existed only on the old side and indexing it raised `KeyError`. The one comparison worth reading — "the check that used to fire, doesn't" — was the one that could not run | `.get` on both sides | `test_a_check_that_goes_to_zero_does_not_crash_the_compare` |
| 28 | `code-regex-pin` failed twice for the same reason | First fix accepted an inline span only; a coder agent answers "give me a regex" with a **python** block (`re.fullmatch(r'...')`), and the check demanded a block tagged `regex` — a tag that barely exists. Judge 5.0, check fail | A pattern literal inside any fenced block, or bare in the prose. The extracted text must still *look* like a pattern, and the prose scan strips fences first — otherwise `` ``` `` plus braces satisfied "contains pattern syntax" and every code block passed | `test_regex_inside_a_python_block_passes`, `test_any_code_block_is_not_automatically_a_regex` |
| 29 | A correct 4.75/5 answer failed on a non-breaking hyphen | The model wrote `‑` (**U+2011**) where `-` was meant; `ast.parse` rejects it as `invalid character '‑'`. Same class as the U+2013 en dash | `validate_code` folds U+2010–2015, U+2212 and soft hyphen to ASCII `-` before parsing | `test_every_dash_in_the_family_is_folded`, plus one asserting the fold does **not** change real subtraction |
| 30 | A check that failed once in 60 passed cost a whole case | `no_meta` matched the bare phrase "source material 2", which is as likely an ordinary sentence about a document as pipeline narration. `no_meta` fired exactly once in the run | Such hits are reported as `advisory` instead of failing the case; real narration ("I'll pass this to the other agents") still fails | `test_a_single_weak_meta_phrase_does_not_fail_the_case` |
| 31 | The regression detector **could not detect a regression** | A red nightly compared a report graded by the old check logic against one graded by the new. Three defects: (a) any negative category counted as a regression (`analysis` has 4 cases, so one flip = −25 points — noise was structurally guaranteed to trip the gate); (b) `check_failures` and `not_graded` were computed and then never compared, so "12 cases regressed" gave nothing to act on; (c) `prompt_fingerprint` hashes prompt *text*, so the largest change to the grading logic in the project's history left the one change-detector identical | Reports record an **evidence fingerprint** (sha of `checks.py`, `judge.py`, `dataset.jsonl`, judge model, threshold). `compare()` returns `newly_not_graded` and `check_failure_delta`, and marks a diff **incomparable** when the case count, the checks or the prompts moved. An incomparable diff is reported, not failed — "we changed the suite" is not "the app regressed." The guard's own follow-up bug: a baseline predating the field compared **empty as equal**, so a missing field now means UNKNOWN | `test_a_diff_across_a_changed_suite_is_not_called_a_regression`, `test_a_baseline_without_an_evidence_record_is_not_comparable`, and `test_a_comparable_diff_still_fails_on_a_real_regression` (the guard must not disarm the detector it protects) |
| 32 | A case ran for **85 minutes and produced nothing** | The per-case deadline was checked *between* stream events. A stream that went **silent** has no events, so there was nothing to check between, and nothing ever fired | The deadline owns a clock independent of the stream | `test_a_generator_that_goes_silent_stops_at_the_deadline`, `test_a_normal_stream_is_not_delayed_by_the_deadline_wrapper` |
| 33 | A full run did **89 minutes of wall clock for 17.3 seconds of work** | `_bounded()` guards the gap between events, but the stream object is created on the calling thread *first*. If that call blocks — the model request, the client, anything before the first token — there is no event and nobody holds a clock. **The third time in this file that a guard was attached one level too low** | The guarantee moves up: a daemon worker runs the case and the runner stops waiting at `timeout_s`. An abandoned case is reported **not graded** and named, the same treatment a provider notice gets | `test_a_case_that_hangs_before_any_event_is_abandoned` (600 s sleep abandoned at 2.00 s); a 5-case suite where #2 hangs finishes in 2.9 s |
| 34 | Abandoning a case silently corrupted **every case after it** | `ToolRecorder.__exit__` never runs for an abandoned case, so the `dispatch_tool` patch stayed installed and each later case's recorder captured *that* wrapper as its "original" — one wrapper deeper per timeout, with every later case recording into a dead recorder. Two more holes in the same fix: the judge is a second unbounded call that runs *after* the answer, and five bare `rec.calls` dereferences raised `AttributeError` on the sentinel | Dispatch restored from a snapshot taken **before** the worker starts (reading it after a timeout captures the wrapper and "restores" the broken state); the judge capped at `EVAL_JUDGE_TIMEOUT` (180 s); the safe local used everywhere | `test_an_abandoned_case_does_not_leave_dispatch_tool_patched`, `test_the_case_after_an_abandoned_one_still_records_its_tools`, `test_a_judge_that_never_answers_does_not_hold_the_run` |
| 35 | A **fresh API key did not fix the lost tail** | Two independent problems, and only one was obvious. Quota: a full run needs ~314,330 input tokens. Pace: at a 10 s pause the run finished in ~35 min, which is **7,567–8,981 tokens/min against a 7,000 cap — 108% of the meter**. A new key gives you the budget; it does not stop you spending it faster than allowed | Pause 25 s (60 cases × 25 s ≈ 50 min ≈ 6,300/min) and the job timeout raised 60 → 90 min. A full run has a **45-minute floor** whatever else you do: 314,330 ÷ 7,000 | `test_the_nightly_pause_can_sustain_a_full_run`, `test_the_job_timeout_allows_a_full_run` (≥ 80 min) |
| 36 | Every full run lost its tail **no matter how it was paced** | The per-minute cap was the only one measured. The other cap was inferred from a 12-case run that spent 4,313 tokens and still 429'd on 10 of 12 — impossible under a 7,000/min limit. Then a full run printed it: `tokens per day (TPD): Limit 200000, Used 198265, Requested 4506` | Recorded: **200,000 tokens/day** on the fast model, against ~314,000 for a full run. **A full run does not fit inside one day of the free tier** — the per-minute cap decides where a run *starts*, the daily cap decides where it *ends*. Reaching 60/60 graded needs a paid tier or a smaller suite, not another pacing tweak | `summarize()` reports coverage per category and refuses a headline rate below 90%, so a capped tail is named instead of averaged in — `test_a_half_run_report_is_inconclusive_not_a_pass_rate` |
| 37 | **`tool recall 0.0%`** on a run where the only relevant case never ran | Exactly one case declares `expected_tools` (`team-slack-bot`) and the provider refused it. An ungraded case has no calls, so `set(expected) <= set()` was `False` and **the case entered the recall denominator as a failure** — a case that never executed scored against the agent | Recall only scores cases that were actually graded, so one ungraded case reports *nothing* rather than *zero*. Silencing a measurement and disarming it are different things | `test_a_case_that_never_ran_is_not_scored_on_tool_recall`, and `test_a_graded_case_that_skipped_its_tools_still_counts_as_a_miss` so the fix cannot disarm the measurement it protects |
| 38 | **The best run in the project's history was reported as a REGRESSION** | `regression = bool(regressed) or bool(worse) or any(v < 0 for v in cats.values())` — three ways to fire, and the third has no floor. On 2026-11-12 13:15 the run posted its best numbers ever: pass rate 60.0 → **76.7%**, judge 4.32 → 4.42, grounding 0.40 → **0.625**, fabrication 16.7 → **10.5%**, p95 119.8 → **85.8 s**, twelve of fifteen categories up. `safety` fell 12.5 (one case of eight) and `coding` 8.4, and that alone turned the verdict red. It stayed green only because it was dispatched by hand with `fail_on_regression=false`; the nightly would have failed on the most successful night the project has had. **My first fix was also wrong**: I assumed the axis was sample size (≥ 8 cases, ≥ 12.5 points) but `safety` has exactly 8 cases and fell exactly 12.5, so it still fired. Found by replaying the real numbers, not by re-reading the code | The axis is **agreement**, not size: a category going down counts only when the overall pass rate went down with it. `regression = bool(worse) or (_cats_confirm and _pass_rate_down)`. Headline metrics still fail the build alone — a rising fabrication rate is a fact about the answers — which is what stopped the fix from disarming the detector it protects | `test_the_best_run_the_suite_ever_had_is_not_called_a_regression` (real 13:15 numbers: False, was True), `test_a_genuine_regression_still_fails_the_build` (True), `test_one_category_slipping_on_a_flat_run_is_not_a_regression` (False), and `test_compare_treats_slower_and_fabricated_more_as_worse` caught the over-correction on the first run |
| 39 | A fix for the lost tail **removed the cap it was meant to protect** | The case token budget (`EVAL_CASE_TOKEN_BUDGET`, 9,000) was fitted to `limit - spent` and returned early whenever it did not fit — so it silently **overrode** the per-request ceiling of 6,000. Eleven cases were refused with `Request too large` and **not one** with `route=budget`, because that branch never refuses: it compacts and returns. The guard looked like it was working while bypassing the thing it was protecting. **110 tests did not catch it**: every one asserted the *case* budget was respected, and none asserted the *request* ceiling still was | The smaller limit wins: `remaining = min(limit - spent, input_budget(model))`. **A fix that adds a limit must be tested against the limit it sits next to** | `test_a_call_near_the_case_limit_is_still_capped_by_the_request_budget`, `test_the_request_budget_wins_even_when_the_case_has_room_left` — both fail with the bug restored. Live: `Request too large` 11 cases → **2**, `guard_compacted` fired for the first time, grounding 0.40 → 0.625 |
| 40 | The CORS test **could not fail** — and CORS was misconfigured | `test_cors_headers_present` built a list of middleware, discarded it, printed `✅ CORS middleware configured` and passed. Deleting `CORSMiddleware` from `api.py` entirely left it green. Underneath the non-test, development ran `allow_origins=["*"]` with `allow_credentials=True`; Starlette turns that into a reflected `Access-Control-Allow-Origin: <attacker origin>` **plus** `Allow-Credentials: true`, which browsers accept — so any site the developer visited could make authenticated cross-origin calls to their local API. The frontend never needed it: it reaches the API through a same-origin `/api` rewrite | Explicit origin lists in **both** environments; the test asserts the middleware is registered, that origins are non-empty, that `*` is never combined with credentials, and that the expected methods/headers are allowed. Sabotaging `add_middleware` now fails it with `assert []` | `test_cors_headers_present`; before/after `curl -H 'Origin: https://evil.example'`: header reflected → **absent** |
| 41 | The CI job named "Test all modules import" **did not install what the image installs** | `integration` (L275) hand-listed five unpinned `pip install` lines while `test` (L38) used `requirements.txt`. It installed the newest `mcp<2` rather than the pinned `mcp==1.30.0`, so the job could stay green while the image broke. It also installed the standalone `fastmcp`, which nothing imports and which `test_version_and_deps.py` asserts must not be a dependency — the MCP server uses `mcp.server.fastmcp`, a submodule of `mcp` | `pip install -r requirements.txt`, one line, matching the `test` job. Verified `mcp==1.30.0` alone provides `mcp.server.fastmcp` | `.github/workflows/main.yml:273–281`; `test_version_and_deps.py::test_unused_fastmcp_is_not_in_requirements` still guards the dependency set |
| 42 | **7 of the 8 shipped feature flags were never read by any code** | `config/feature_flags.json` shipped `enable_advanced_rag`, `enable_phoenix_tracing`, `enable_caching`, `enable_rate_limiting`, `enable_websockets`, `enable_file_upload`, `enable_beta_features` — each with **zero** `is_enabled(...)` call sites. Setting any of them to `false` changed nothing: `api.py` calls `rate_limiter.is_rate_limited()` unconditionally. Three of the names also exist in a *second* flag system (`modules/config.py::FeatureFlags`, from `FEATURE_*` env vars), so there were two knobs per concept and neither gated the behaviour | The seven deleted; `enable_mcp_agents` kept because it is genuinely read twice. A new test fails if a flag is ever added to the JSON that no code asks about | `test_every_shipped_flag_is_actually_read` — fails with `flags configured but never read by any code: ['enable_beta_features']` when one is added back |
| 43 | A **validation function that nothing called** — declared limits were enforced nowhere | `modules/security.py` declares `MAX_FACT_KEY_LENGTH = 100` and `MAX_FACT_VALUE_LENGTH = 1000`, and defines `validate_fact_key` / `validate_fact_value` beneath them. Neither was called from anywhere. `POST /remember` was capped by its Pydantic model, so an audit stopping there would have concluded the limits were live — but six other call sites build a fact from free text (`key, value = content.split("=", 1)`), where `content` is a chat message capped at **10,000** characters. A 10,000-char message became a 10,000-char fact | Enforced in `FactMemory.remember()`, the one function every caller goes through, so the chat path is covered as well as the endpoint | `test_security.py::TestFactInputLimits` — 5 tests: oversized key, oversized value (the chat path), empty value, unaffected happy path, and the endpoint's own 422 |
| 44 | `modules/services.py` — **84 lines kept alive by a test that existed to import it** | A service locator (`Services`, `get_services`, `reset_services`) exposing lazy singletons for database, RAG, memory, facts and websocket. **Zero importers, zero references** anywhere outside `tests/test_enterprise.py::test_services_singleton`, whose only assertion was `get_services() is get_services()`. Its only other inbound reference in the repo was a row in `docs/DARK_MODULES.md`'s own table. Deleting the test alone would have deleted the evidence that it was unused | Module deleted; `broadcast_message`, `get_online_count` and `reload_config` deleted with it. The test now asserts the file stays gone, and `DARK_MODULES.md` carries a dated correction | `test_dead_service_locator_stays_deleted`; `DARK_MODULES.md` addendum 2026-11-13 |

**Operations runbook items** (no code change): a kubelet image pull that hung was fixed by
pulling with `crictl pull` and deleting the stuck pods; Prometheus uses a ReadWriteOnce volume,
so config changes are applied with `POST /-/reload` instead of a restart.

---

---

## Known limits

### Open, not yet fixed

| Item | Why it is still open |
|---|---|
| **Logout does not revoke tokens** | Behavioural: revoking on logout signs out every other tab. The one-line fix is documented, not taken |
| **Citations are filenames, not evidence** | You get `report.pdf`, not the passage. Three of four citation checks were never wired up (S4) |
| **`@team` has no latency SLO** | 90–155 s runs, free-tier bound. Genuine work, needs profiling |
| **Migrations verified on SQLite only** | Production is PostgreSQL. The three things it does not prove are listed in [`docs/ROADMAP.md`](docs/ROADMAP.md) |
| **The judge is unvalidated** | Same model family as the thing it grades, never checked against human labels. Every judge score is quoted as an instrument, not a truth |

### What is honestly not done

- **Frontend tests: 0 across 34 `.tsx` files.** Out of scope by decision — this
  repository presents backend and LLMOps work, not UI. The number stays because
  hiding a real gap is the failure this whole audit was about.
- **`k8s/` is parked**, not abandoned. Manifests are complete and were verified
  against a live cluster; CI deployment is gated on an `ENABLE_DEPLOY` variable that
  is not set. See [`docs/CLOUD_HARDENING.md`](docs/CLOUD_HARDENING.md).
- **No Alertmanager.** Alerts print into Prometheus and are delivered nowhere.
- **The eval is a smoke test, not a benchmark.** 60 cases, one run per night, numbers
  that move for instrument reasons as often as app reasons.

---

## What this project is actually about

The features are ordinary — agents, RAG, a dashboard. **What is not ordinary is that
nothing here was allowed to be asserted without a measurement.**

- A test that could not fail was found and fixed: `test_cors_headers_present` printed
  a checkmark and passed with CORS deleted.
- A number written for weeks turned out to be 19% when finally counted, not "mostly".
- A gate that compared itself to yesterday was green for thirteen nights while the
  thing it measured got worse.
- A migration system that never ran in the shipped image, and failed silently.

**44 bugs, 25 of my own mistakes, and 130 findings are recorded.** The mistakes file
is [`docs/MY_ERRORS.md`](docs/MY_ERRORS.md) — it exists because it is the most useful
document here. The rule the other documents follow:

> **A green test suite proves the tests ran, not that the check works.**

If a specific test is named, it was broken on purpose and watched failing before the
fix was accepted. Where that could not be done, the document says so.

---

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). The short version: run
`pytest tests/ -q -m "not mcp"`, keep the coverage gate green, and if you add a
number to a document, add the command that produced it.

## License

MIT — see [`LICENSE`](LICENSE).
