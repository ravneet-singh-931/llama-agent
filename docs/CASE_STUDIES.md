# Case studies

This is a guided tour of seven audit areas, with links to the detailed findings.
It is a **retrospective**, not a current health report; results describe their
original scope. The 2026-11-10 documentation pass did not run the full suite, a
provider-backed evaluation, or a live-cluster check. Later-dated source-note
claims are retained as provenance, not independently verified here.

Across these cases, the recurring risk is a plausible result with a weak or
misplaced boundary: an incomplete denominator, a missing input, a misleading
metric, a silent fallback, or a configuration mistaken for deployment. Some
findings are application bugs; others concern evaluation instruments or
operational evidence.

| Area | Document | Scope | Historical example (not a current benchmark) |
|---|---|---|---|
| **1. Measurement** | [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) | 20 numbered findings (1–15, 17–21) | One 60-case run reported 21/60 (35%) with 31 ungraded; 21/29 attempted cases passed (72.4%). |
| **2. Agents** | [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) | Agent, critic, tool-use, latency, and evaluator-boundary findings | A recorded team step took 309 s against a 300 s case limit. |
| **3. Observability** | [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) | Nine numbered findings | A controlled 2.0 s stream was recorded as 0.002 s before the timer fix; the later test recorded 2.008 s. |
| **4. RAG** | [`RAG_FINDINGS.md`](RAG_FINDINGS.md) | R1–R6 plus ten preserved legacy rows | On a six-document / 44-question corpus, the three setups each reached 35/38 at hit@6. |
| **5. Security** | [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) | Initial four questions plus later S5–S9 additions | S9.1–S9.5 are open; S9.6 is a helper-level observation, not an API-path reproduction. |
| **6. Module usage** | [`DARK_MODULES.md`](DARK_MODULES.md) | Historical AST/reference audit of 11 modules | 23 of 61 public names lacked outside-file references in that audited set; this does not mean the modules themselves are unused. |
| **7. Kubernetes** | [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) | Eight cluster checks plus a later CI integration check | Several results came from a historical kind cluster; no current cluster state was checked here. |

---

## Part 1 — Measurement

**What was built.** A 60-case eval suite with rule checks, figure grounding, and
an LLM judge. The checked-in workflow config describes scheduled runs and report
comparison; that configuration is not evidence a current nightly ran. See
[`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) for the recorded coverage and result limits.

**What broke.** The evaluation findings document currently has 20 numbered entries.
It records defects in the grader, runner, coverage accounting, comparison logic, and
quota handling; several are faults in the measuring process rather than the agent.
The different count summaries in older notes describe different snapshots/scopes.

**Three historical examples:**

- **35% was not an overall quality score.** In one run, quota ran out at case 29:
  21 cases passed, 8 failed, and 31 were ungraded. The raw 21/60 was 35%; among the
  29 attempted cases, 21/29 passed (72.4%). The revised reporting distinguishes
  `INCONCLUSIVE` coverage patterns; it does not treat every run below a single 90%
  threshold identically.
- **A better run was reported as a regression.** A historical comparison showed
  pass rate 60.0 → 76.7%, judge 4.32 → 4.42, and p95 119.8 → 85.8 s, yet the verdict
  was red because individual categories slipped. The before/after numbers are from
  that recorded comparison, not a current eval.
- **89 minutes of wall clock for 17.3 seconds of work.** A per-future timeout was
  applied where a per-level deadline was needed; the old result is documented in
  [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md).

**Recording support exists; a recording bundle is not committed.** A local run can
write a bundle with `--record DIR` and replay it with `--replay DIR` without provider
calls. This checkout's `evals/recordings/` contains only its README. The nightly
workflow uploads artifacts with 90-day retention, so replaying a past CI run requires
that artifact to remain available and be downloaded. See
[`RUNNING_TESTS.md`](RUNNING_TESTS.md) and [`docs/ROADMAP.md`](ROADMAP.md).

---

## Part 2 — The agents

**What was built.** Five specialists (research, coder, writer, planner, analyzer), a
`@team` orchestrator that runs them as a DAG, a critic, and shared prompt rules.

**What broke.** Six findings. Five were bugs, all fixed with tests. The sixth was the
discovery that one of the five instruments had never been scored at all. A later
source note reports 3 of 4 before the fix and 4 of 4 after; this four-case smoke
test is not a calibration. None was a model quality problem; the first four were
a missing input or a misplaced boundary, and the last two are that same pattern
in the graders.

| # | The agent answered | Without |
|---|---|---|
| 1 | a critique | the sources and the date — so it correctly called a right answer wrong |
| 2 | a synthesis | an instruction not to repeat its inputs |
| 3 | a tool-using step | a rescue path that covered the *stream*, not just the call |
| 4 | a DAG level | a deadline that applied to the level, not each future |

**Recorded test/evaluation evidence.** Fix 3 moved two team cases **3.5 → 5.0** and
**1.25 → 5.0**; six of its eight tests were reported to fail against the old code.
For Fix 4, a later source note corrects the earlier "1.0 s rather than 3 s" wording:
1.0 s was the test's assertion bound, not a measurement. The note reports 0.50 s fixed
vs 1.50 s buggy. See [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) finding 11a.

**Finding 5 — the checker parsed the examples instead of running them.**
`code-intervals` was recorded with a score of **1.25** on *"write a Python function
that merges overlapping intervals, with three doctest examples"*. The archived note associates it with CI run **43279398224** and timestamp
`2026-11-12T18:23Z` (later than this documentation snapshot); the run is retained as
source-reported evidence. The cited failure mechanism was `ast.parse`: it proved the answer was
well-formed, not that it worked. The investigation reports that a `merge()` returning
its input unchanged passed the check despite failing its doctests. The evaluator was
then changed to run doctests in a subprocess with a 5 s timeout. **The 1.25 itself has
not been re-scored**; fixing an instrument does not re-grade an old run.

**Finding 10 — the critic had never been scored at all.** Every test of the critic
replaced the model before the assertion ran (`_fake_chat(captured, "OK")`, then assert
that a stub told to say OK says OK). So the suite proved the sources and date reached
the *prompt* and never that the critic used them. There was no golden set and no
labelled sample.

`evals/golden/critic_cases.jsonl` is four answers whose correctness is already known,
and the first two are a **control**: same task, same 317-character source, same source
length — only the answer changes. One is supported by the source; the other grafts
three plausible numbers onto it that appear nowhere. Pass both and the critic is not
reading the source.

The third case is the one that cannot be won by string matching. Its figures all appear
in the source (`total=2, supported=2, unsupported=[]`), but the answer says accuracy
*rose* 62% to 76% when the source records it *falling* 76% to 62%. Only a reader catches
that. It is the concrete reason the LLM critic and the deterministic check are paired
instead of ranked.

**Offline** the test suite checks the set's shape, the control invariant, that the
contradiction case is grounding-clean, that the critic receives the sources and the
date, and that the fix fires only where it should. **It cannot score accuracy and does
not pretend to.** That needs `scripts/check_critic.py`: four real calls, `--json` writes
the verdicts, and the replay test checks the optional recording when present.

**Source note (2026-12-10).** It reports **3 of 4** before the fix. The three that passed are the
news - the control pair got opposite verdicts from one source, so the critic really
reads it - and the failure was `no-sources`, where there was nothing to read at all.
It answered **OK**, because its prompt says *"when sources are given, check facts
against them"* and says nothing about when they are not. So *"I checked and it is
fine"* and *"I had nothing to check against"* both came back empty, and empty is read
as a pass.

**Historical source-path finding.** Before the team-path fix, the non-streaming
`@team` path called the critic without the sources, unlike the streaming path. The
reviewer of that synthesis therefore lacked evidence at that time. The current code
passes sources on both paths; this example is a record of the defect and fix, not a
claim about the present implementation. See [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md)
for the detailed evidence.

The fix has two halves: give the team critic the evidence, and tell it when it cannot
check. The second must not ship without the first, or every non-stream `@team` request
ends in a refusal. The same source note reports **4 of 4** after the fix; only `no-sources`
moved. The generated verdict JSON is absent from this checkout, so that reported
score cannot be replayed here.

**What the reported 4 of 4 does not cover.** The new rule keys on a **numeric** claim, so an
evidence-free false statement with no figures - *"Einstein invented the telephone"* -
does not engage it, and the critic is still free to answer OK. That is verified by
direct call and pinned by a test so it cannot be assumed away. **The four-case set exercises the rule's target case; it does not show that the critic
cannot be fooled**, and the docs say which is which.

---

## Part 3 — Observability

**What was built.** Prometheus metrics per pod, Grafana dashboards, Phoenix traces (one
`GroqLLM.chat` span per LLM call), Loki logs, and per-route SLOs on `/chat/stream`.

**What broke.** The first three findings focus on metrics that reported a misleading
number or no signal. The full observability document has nine numbered findings,
including later work on tracing, logging, alert delivery, and SLA accounting. A wrong
metric can be more dangerous than no metric because it is easy to trust.

- **p50 0.5 s on the dashboard, ~3 s in the pods.** Prometheus scraped the load-balanced
  Service, so two pods' series interleaved. Every individual data point was true. The
  aggregate was fiction.
- **"No data" instead of 0%.** A counter series does not exist until it fires, so *zero
  failures* and *no signal* rendered identically. Absence of evidence read as absence of
  problems.
- **A 2.0 s stream measured as 0.002 s.** The timer stopped when headers were ready —
  before a streamed answer began. A **1,000× understatement**, silently, for the life of
  the endpoint.

**Later source note:** `OBSERVABILITY_FINDINGS.md` reports about **5 µs per span**
(~64 µs for a 13-span run, about 0.003% of a 2 s answer), dated 2026-11-13. This
is a scoped historical measurement, not a fresh benchmark. The alert-delivery
limitation is also documented there.

---

## Part 4 — The cluster

**Recorded scope.** The cluster findings describe a historical kind-lab exercise:
backup timing, autoscaling, NetworkPolicy, image pins, restore, and Pod Security. A
later static inventory in [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) counted 30
YAML files and 87 top-level `kind:` declarations; that text count is not schema
validation or a live Kubernetes object count. The current `docker-compose.yml` separately defines 13
services; these are different inventories. No live cluster was inspected for this
documentation pass.

**What the historical checks found.** The recurring lesson is that manifests can
work as written while assumptions about timing, metrics, or storage are wrong.

- **The backup job was reported to fail on three nights.** The account says a missed
  02:00 UTC job ran at boot, 13 s after Postgres started and before it accepted
  connections. A later test scaled Postgres to zero and observed the job wait before
  completing; this is a recorded cluster result, not a current run.
- **Autoscaling initially lacked metrics-server data.** The historical check recorded
  `cpu: <unknown>` before adding metrics-server and `3%/70%` afterward. Neither value
  is asserted for a current cluster.
- **A restore drill was reported to compare six table row counts successfully.** The
  result is bounded to that drill; it is not a current backup/restore guarantee.
- **NetworkPolicy and image-pin checks** are described in the cluster document; static
  manifest presence and an earlier cluster result are distinct evidence.

---

## Six cross-cutting lessons

| Part | What was actually wrong |
|---|---|
| Measurement | guards attached one level too low — and a gate that only compares to yesterday |
| Agents | agents answering without the input they needed |
| Observability | the instrument reporting a true number about the wrong thing |
| RAG | quality features that reported success while doing nothing |
| Security | a claim that was true about the function and false about the posture |
| Cluster | correct configuration for the wrong assumption |

Across these six areas, several failures were quiet: a plausible answer, a plausible
number, or a plausible green dashboard. That is a recurring theme, not a claim that
every subsystem failed in the same way. The countermeasure is to measure the relevant
behavior and its denominator, then state what the check cannot establish.

---

## Reading order

1. **This file** — the map.
2. [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) — the largest, and the one with the most numbers.
3. [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) — shortest; what the product actually gets wrong.
4. [`RAG_FINDINGS.md`](RAG_FINDINGS.md) — six RAG findings plus preserved source rows;
   the small-corpus measurement and configuration-dependent runtime limits are explicit.
5. [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) — the original four questions plus
   later findings; it is not a penetration-test report.
6. [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) — nine numbered findings,
   including tracing overhead and alert-delivery limits.
7. [`DARK_MODULES.md`](DARK_MODULES.md) — a module-reference audit and the correction to
   its original premise.
8. [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) — recorded checks, commands, and the
   limits of historical cluster evidence.

The [bug register](BUGS_FOUND.md) contains the numbered fixes and their cited evidence.
It currently lists rows 1–44; use that file's table rather than older count claims.

---

## The critic finding, in plain words

The section above is the engineering version. This is the same finding written
for someone who will read it once and needs to understand it — no line numbers,
no jargon.

**In one sentence:** an AI fact-checker counted *"nothing to check"* as
*"everything is correct."*

**1. The setup.** A "critic" is an AI reviewer. Every answer the agent produces
is shown to the critic, along with the source documents the answer was built
from, and the critic either says OK or lists problems. Only then does the user
see the answer.

**2. The false sense of security, in that test snapshot.** The recorded critic
suite was green, but four of its five tests replaced the real AI with a fake that
always replied "OK", then checked that the fake's "OK" came back as a pass. This
explains why that historical green result did not validate critic accuracy; it is
not a report of the current suite's status. **The tests were checking the plumbing, not the judgement.**
Green tests said the wires were connected. They said nothing about whether the
thing on the other end was thinking.

**3. The real test — four cases, answers already known.**

- **Cases 1 and 2** used **the same source document.** One answer quoted the
  numbers from it correctly; the other invented three numbers that appear
  nowhere. The critic **passed the true one and caught the false one.**
- **Case 3** had every number correct and the meaning **reversed** — the source
  said quality went *down*, the answer said it went *up*. The automated check
  (which only asks "is this number present?") scored it perfect. **The critic
  caught it.** That is the reason to have both kinds of check, not one.
- **Case 4** had **no source document at all.** Instead of *"I can't verify
  this,"* the critic said **OK.**

**4. The root bug, as recorded before the fix.** The code treated an **empty reply**
from the critic as **"passed."** When the critic had no evidence to check against,
it had nothing to say, so it said nothing—and silence was read as approval. The
investigation also found that the non-streaming `@team` path then called the critic
without sources. The current code path is described separately above; this is the
historical defect, not a claim about today's routing.

**5. The honest lesson.** After fixing it, the score was 4 out of 4. Then the
fix itself was tested with an obvious lie and no source — *"Einstein invented the
telephone."* The new rule looks for **numbers**, and that sentence has none, so
the lie still passes. **A fix is only as wide as the case it was written for, and
the only way to know the width is to attack it.**

**What a reader should take from this:** a green test suite is evidence that the
tests ran, not that the check works. The check that matters is the one you tried
to break and could not.
