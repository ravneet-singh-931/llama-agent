# The findings documents — read this first

Every part of this project has its own document. They are not summaries: each
finding is **symptom → cause → fix → the test or number that proves it**.

**That is a claim about the findings documents, not about all 26.** The
reference and learning files - `FILE_MAP`, `GLOSSARY`, `REQUEST_FLOW`,
`RUNNING_TESTS`, `SLO`, `EVAL_MASTERY_MAP`, and the three in `notes/` - describe
rather than claim, and they carry no proof obligation because they assert
nothing about the system's behaviour.

Where the proof *is* a sabotage ("break it deliberately, watch a test fail"), it
appears in **9 of 26** documents: `COVERAGE_API` (46 mentions), `MY_ERRORS` (23),
`AUDIT_OVERVIEW` (4), `DARK_MODULES` and `DEFENCE_SHEET` (3 each), and
`CASE_STUDIES`, `CI_FINDINGS`, `E2E_JOURNEY` and `GLOSSARY` (1 each). The other
findings documents prove their claims by measurement, by a named test that
passes, or by a quoted command output - not by sabotage.

This page is the map. Start at the table, then open the one document that
interests you. You do not need to read them in order.

**31 documents, 11,054 lines** — 28 in `docs/` and 3 in `docs/notes/`. The counts
below are counted from the files, not remembered.

---

## The findings

These record something that was wrong, what it cost, and what changed.

| Document | Lines | Holds | Status |
|---|---:|---|---|
| [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) | 1,451 | **20 findings** (numbered 1–15, 17–21) + 23 table rows from `diagrams/`. The measuring stick: 60 cases, judges, grounding, regression detection | ✅ |
| [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) | 847 | **S1–S9.** Auth, CORS, containment, PII, refresh-token rotation. S9 lists six open findings, recorded not fixed | ✅ 8 fixed, S9 open |
| [`COVERAGE_API.md`](COVERAGE_API.md) | 1,237 | Measured `api.py` coverage: 46% → **74%**. Line by line, not estimated | ✅ |
| [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) | 579 | The five agents, the critic, the orchestrator. 6 prose findings + **97 table rows** | ✅ 4 open, reasoned |
| [`DARK_MODULES.md`](DARK_MODULES.md) | 517 | **11 modules, 2,928 lines**, and **23 of 61 public names** never referenced outside their own file | ✅ |
| [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) | 451 | **9 findings.** Tracing, metrics, the log module, alert rules. A 2.0 s stream recorded as 0.002 s | ✅ |
| [`RAG_FINDINGS.md`](RAG_FINDINGS.md) | 403 | **R1–R6 + 10 table rows.** Retrieval, reranking, caches, cross-user leaks | ✅ 6 fixed |
| [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) | 366 | **8 cluster checks** against 30 YAML files / 87 objects, on a live 1-node cluster | ⏸ cluster work parked by decision |
| [`CODE_QUALITY.md`](CODE_QUALITY.md) | 219 | **8 findings.** Two feature-flag systems, 60 silent handlers, 31 unused locals, the Streamlit deletion, the route split | ✅ |
| [`CI_FINDINGS.md`](CI_FINDINGS.md) | 192 | **8 findings.** Every one the same failure: the job reported success for something it did not do | ✅ |
| [`MIGRATIONS.md`](MIGRATIONS.md) | 138 | `create_all` cannot add a column. Alembic baseline, the logger bug, the env leak | ✅ verified on SQLite only |
| [`E2E_JOURNEY.md`](E2E_JOURNEY.md) | 74 | The first end-to-end test, and the four wrong assumptions it caught | ✅ |
| [`DRIFT_FINDING.md`](DRIFT_FINDING.md) | 163 | **F144.** Thirteen green nights while fabrication went 6.88% → 12.93% | ✅ recorded |

## The meta documents

| Document | Lines | Holds |
|---|---:|---|
| [`AUDIT_OVERVIEW.md`](AUDIT_OVERVIEW.md) | 252 | **The whole audit, 13 parts, in the order it happened**, with the verdict on each |
| [`ROADMAP.md`](ROADMAP.md) | 268 | **Where every part stands now.** 15 rows, status, and the reason beside each open item |
| [`CASE_STUDIES.md`](CASE_STUDIES.md) | 267 | The same work as four long-form write-ups. **If you read one file to judge the repo, read this** |
| [`MY_ERRORS.md`](MY_ERRORS.md) | 519 | **25 mistakes I made while auditing this repo**, what each cost, and the rule that came out of it |
| [`DEFENCE_SHEET.md`](notes/DEFENCE_SHEET.md) | 506 | What a senior LLMOps engineer will ask, the honest answer, and **50 highlights ranked** |
| [`EVAL_POST_INVENTORY.md`](notes/EVAL_POST_INVENTORY.md) | 424 | **27 verified postable entries (A1–D6)** with what must not be quoted, and a queue of what shipped |

## Learning material

| Document | Lines | Holds |
|---|---:|---|
| [`EVAL_MASTERY_MAP.md`](EVAL_MASTERY_MAP.md) | 394 | **Every eval file and all 218 eval tests**, in reading order |
| [`GLOSSARY.md`](GLOSSARY.md) | 204 | Every term the code and docs use, defined, with where each lives |

## Notes — `docs/notes/`

**These are the author's own working notes, not findings about the code.**
They live in a separate folder so a reader is not surprised by them: an index of
what to post on LinkedIn, a plan for studying the codebase, and a list of the
questions a senior engineer might ask in an interview. None of them measures
anything about the application.

| Document | Lines | Holds |
|---|---:|---|
| [`DEFENCE_SHEET.md`](notes/DEFENCE_SHEET.md) | 506 | What a senior LLMOps engineer will ask, the honest answer, and **50 highlights ranked**. **Interview preparation** |
| [`STUDY_PLAN.md`](notes/STUDY_PLAN.md) | 568 | **28 sessions**, each with a file, a reason, a command, and a question you should be able to answer. **A study plan** |
| [`EVAL_POST_INVENTORY.md`](notes/EVAL_POST_INVENTORY.md) | 424 | **27 verified postable entries (A1–D6)** with what must not be quoted, and a queue of what shipped. **A content plan** |

## Reference

| Document | Lines | Holds |
|---|---:|---|
| [`FILE_MAP.md`](FILE_MAP.md) | 165 | **All 39 modules, the frontend routes, all 70 test modules, `config/`** — what each file is for |
| [`BUGS_FOUND.md`](BUGS_FOUND.md) | 79 | **All 44 bugs found and fixed** — symptom, root cause, fix and proof for each; moved out of the README 2026-12-13 |
| [`REQUEST_FLOW.md`](REQUEST_FLOW.md) | 146 | One `POST /chat`, step by step through real line numbers |
| [`RUNNING_TESTS.md`](RUNNING_TESTS.md) | 130 | The CI command, why each flag exists, and the traps that cost real time |
| [`ENVIRONMENT.md`](ENVIRONMENT.md) | 103 | **Every environment variable** — required, storage, models, auth, RAG, agents, observability, deploy flags — plus the ones that look like settings but are not read by the app |
| [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md) | 124 | **The nine cloud points**, what is a manifest vs a scaffold, the Kubernetes deploy, the deploy flags, and the parked CI deploy |
| [`COMMANDS.md`](COMMANDS.md) | 97 | **The commands**, and the ones that reproduce each number quoted in these documents |
| [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) | 89 | The four failures that cost real time, and where else to look |
| [`SLO.md`](SLO.md) | 70 | Chat latency SLOs per route, and the multi-window burn-rate alerts |

---

## Where to start, depending on why you are here

- **"What has actually been done?"** → [`ROADMAP.md`](ROADMAP.md) for the state,
  then [`AUDIT_OVERVIEW.md`](AUDIT_OVERVIEW.md) for the order it happened in.
- **"Is this repo worth my time?"** → [`CASE_STUDIES.md`](CASE_STUDIES.md). Four
  write-ups, one per area, with the numbers.
- **"Show me the worst bug."** → [`CASE_STUDIES.md`](CASE_STUDIES.md) Part 1,
  where the eval published **35%** while **72.4%** of the cases that actually ran
  had passed.
- **"Is my data safe from other users?"** → [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md)
  and [`COVERAGE_API.md`](COVERAGE_API.md).
- **"Can I trust the test numbers?"** → every document ends with sabotage
  results. If a test is named, it was broken on purpose and watched failing
  before the fix was accepted.

## The rule these documents follow

Three things are not allowed here, and each one was a real mistake that got
caught and corrected:

1. **A number that was not measured.** "Mostly error branches" was written for
   weeks; when it was finally counted it was 19%. That correction is in
   `COVERAGE_API.md`.
2. **A check that was never seen to fail.** `test_cors_headers_present` printed
   a checkmark and passed with CORS deleted. A green test is evidence of a test;
   only a failing sabotage is evidence of a check.
3. **A finding that was already documented.** Re-reporting a known issue as new
   work is how a backlog stops meaning anything.

## What is deliberately not covered

- **`k8s/`** — parked by decision, not abandoned. `KUBERNETES_CHECKS.md` records
  what was verified before that decision.
- **Deploy to staging/production** — the jobs are skipped on purpose while work
  goes elsewhere. They are not broken. See `CI_FINDINGS.md` #7.
- **Frontend tests** — **0 across 34 `.tsx` files**, and **out of scope by the
  owner's decision**: this repository is presented for its backend and LLMOps
  work, not its UI. Recorded rather than left as an implied gap.

## Counts, and how they are kept honest

`docs/` used to carry several numbers that were true when written and were never
re-checked. Three of them were corrected on 2026-12-13 and each had a
denominator:

| Claim | Was | Is | Why it drifted |
|---|---|---|---|
| Test modules | 62 | **70** | the audit added tests and nobody updated the map |
| Test results | 1251 passed, 1 xfailed | **1300 passed, 7 skipped** | 1267 on 2026-11-15, then +34 tests in three commits; re-measured 2026-12-13 |
| `AGENT_FINDINGS` size | "5 fixed, 4 open" | **6 prose + 97 rows** | 130 findings were moved in from `diagrams/` |

### The counting rule, stated once

Finding numbers in these documents are **not contiguous**, and every count in
this index follows one rule: **count the headings, and treat the highest number
as the highest number - they are different figures, and both are given.**

| Document | Findings | Numbered | Gap |
|---|---:|---|---|
| `EVAL_FINDINGS` | **20** | 1–15, 17–21 | **no 16** — reserved, then merged into 15 |
| `AGENT_FINDINGS` | **6** prose + 97 rows | 1–5, 10 | rows use `F13`–`F142` |
| `RAG_FINDINGS` | **6** | R1–R6 | plus 10 rows `F14`–`F25` |
| `SECURITY_FINDINGS` | **9** | S1–S9 | S9 is a list of six open items |
| `OBSERVABILITY_FINDINGS` | **9** | 1–9 | |
| `KUBERNETES_CHECKS` | **8** | 1–8 | |
| `CODE_QUALITY` | **8** | 1–8 | |
| `CI_FINDINGS` | **8** | 1–8 | |
| `MY_ERRORS` | **25** | 1–25 | |
| `EVAL_POST_INVENTORY` | **27** | A1–A7, B1–B8, C1–C6, D1–D6 | |
| `ENVIRONMENT`, `CLOUD_HARDENING`, `COMMANDS`, `TROUBLESHOOTING` | **not findings** | — | new 2026-12-13, moved out of the README |

`F49`, `F54` and `F55` do not exist. They were never assigned, and the numbering
was left alone rather than renumbered, because every other document cites the
IDs that do exist.

**Two findings were both numbered 20** in `EVAL_FINDINGS` until 2026-12-13: the
floors finding (which stayed 20) and the drift finding appended at the end. The
drift one is now **21**. That is why the highest number is 21 and the count is
20.
