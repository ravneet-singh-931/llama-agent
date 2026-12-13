# Case studies

The project in seven parts, each with the document that proves it and the numbers that
back it. If you read one file to judge whether this repo is worth your time, read this
one — it is an index, and every claim in it links to the evidence.

> **Where the work stands right now:** all seven parts are finished. Each has its own
> findings document, and every claim in those documents traces to a test that fails if
> the bug is put back, or to a committed command whose output is quoted next to it.

**The organising idea:** the interesting thing about this project is not that it has
five agents, a RAG pipeline and a Kubernetes deployment. It is that **every part of it
was measured, and the measurement was wrong at first**. Seven separate parts, seven
different kinds of wrong.

| Part | Document | Findings | The headline number |
|---|---|---|---|
| **1. Measurement** | [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) | 21 | the suite published **35%** when the real figure was **72.4%** |
| **2. The agents** | [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) | 5 fixed, 4 open | a team step hung for **309 s** against a 300 s limit |
| **3. Observability** | [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) | 4 | a 2.0 s stream measured as **0.002 s** |
| **4. RAG** | [`RAG_FINDINGS.md`](RAG_FINDINGS.md) | 6 | the "cross-encoder reranker" was keyword overlap |
| **5. Security** | [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) | 4 | the safeguard was on the endpoint nobody uses |
| **6. The dark modules** | [`DARK_MODULES.md`](DARK_MODULES.md) | 23 dead names | "undocumented" had been read as "unused" — and it is a third of the surface, not all of it |
| **7. The cluster** | [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) | 8 checks | a nightly backup failed **3 nights** because the PC is off at 02:00 |

---

## Part 1 — Measurement

**What was built.** A 60-case eval suite: rule checks, figure grounding, and an LLM
judge, run nightly in CI and diffed against the previous run.

**What broke.** 19 findings, and **17 of them were in the harness, not the agent.** The
measuring stick was wrong far more often than the thing being measured.

**The three that matter:**

- **35% was not a score.** The free tier ran out at case 29; 31 unanswered cases entered
  the denominator as failures. Among cases that ran it was 72.4%. *The suite published
  its own outage as its quality.* It now refuses a pass rate below 90% coverage.
- **The best run in the project's history was reported as a regression.** Pass rate
  60.0 → 76.7%, judge 4.32 → 4.42, p95 119.8 → 85.8 s — and two categories slipping by
  one case each turned the verdict red. It stayed green only because it was dispatched
  by hand.
- **89 minutes of wall clock for 17.3 seconds of work.** A per-future timeout where a
  per-level deadline was needed, for the third time in the same file.

**Reproducible now.** A full run needs ~314,330 input tokens against a 200,000/day cap,
so it could never be re-run from scratch. It records once and replays for zero tokens,
and a replay needs no API key:
`python evals/run.py --replay evals/recordings/<run>`.

---

## Part 2 — The agents

**What was built.** Five specialists (research, coder, writer, planner, analyzer), a
`@team` orchestrator that runs them as a DAG, a critic, and shared prompt rules.

**What broke.** Six findings. Five were bugs, all fixed with tests. The sixth was the
discovery that one of the five instruments had never been scored at all - it then
scored 3 of 4, the failure was a real hole, and after the fix it scores 4 of 4. None
was a model quality problem; the first four were a missing input or a misplaced
boundary, and the last two are that same pattern in the graders.

| # | The agent answered | Without |
|---|---|---|
| 1 | a critique | the sources and the date — so it correctly called a right answer wrong |
| 2 | a synthesis | an instruction not to repeat its inputs |
| 3 | a tool-using step | a rescue path that covered the *stream*, not just the call |
| 4 | a DAG level | a deadline that applied to the level, not each future |

**Live proof.** Fix 3 moved two team cases **3.5 → 5.0** and **1.25 → 5.0**; **6 of its
8 tests fail against the old code**. Fix 4: three hanging steps now return in **1.0 s**,
not 3 s.

**Finding 5 — the checker parsed the examples instead of running them.**
`code-intervals` scored **1.25** on *"write a Python function that merges overlapping
intervals, with three doctest examples"* — CI run **43279398224**, 2026-11-12T18:23Z.
The check called `ast.parse`: it proved the answer was well-formed, not that it worked.
Measured directly: `merge()` returning its input unchanged, wrong on all three of its
own doctests, passed `{'pass': True}`. Fixed by running the doctests in a subprocess
with a 5 s timeout. **The 1.25 itself has not been re-scored** — fixing an instrument
does not re-grade a past run, and the document says so.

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
the verdicts, and the replay test pins the recorded score from there.

**Then it was run, twice.** Before the fix: **3 of 4**. The three that passed are the
news - the control pair got opposite verdicts from one source, so the critic really
reads it - and the failure was `no-sources`, where there was nothing to read at all.
It answered **OK**, because its prompt says *"when sources are given, check facts
against them"* and says nothing about when they are not. So *"I checked and it is
fine"* and *"I had nothing to check against"* both came back empty, and empty is read
as a pass.

**That was live, not hypothetical.** `multi_agent.py:1751`, the non-streaming `@team`
path, called `critique(task, final_result)` with **no sources at all**, while the
streaming path at `:1908` passed them. The reviewer of a five-agent synthesis had never
seen a single piece of the evidence. It is Finding 1 again, fixed in v3.4.2 for the
single-agent paths and never applied here.

The fix has two halves: give the team critic the evidence, and tell it when it cannot
check. The second must not ship without the first, or every non-stream `@team` request
ends in a refusal. After the fix: **4 of 4**, and the only verdict that moved was the
one that was wrong.

**What the 4 of 4 does not cover.** The new rule keys on a **numeric** claim, so an
evidence-free false statement with no figures - *"Einstein invented the telephone"* -
does not engage it, and the critic is still free to answer OK. That is verified by
direct call and pinned by a test so it cannot be assumed away. **Four answers prove the
case the rule was written for, not that the critic cannot be fooled**, and the docs say
which is which.

---

## Part 3 — Observability

**What was built.** Prometheus metrics per pod, Grafana dashboards, Phoenix traces (one
`GroqLLM.chat` span per LLM call), Loki logs, and per-route SLOs on `/chat/stream`.

**What broke.** Three findings, all of them **a metric that reported the wrong number** —
which is worse than no metric, because a wrong one gets read and trusted.

- **p50 0.5 s on the dashboard, ~3 s in the pods.** Prometheus scraped the load-balanced
  Service, so two pods' series interleaved. Every individual data point was true. The
  aggregate was fiction.
- **"No data" instead of 0%.** A counter series does not exist until it fires, so *zero
  failures* and *no signal* rendered identically. Absence of evidence read as absence of
  problems.
- **A 2.0 s stream measured as 0.002 s.** The timer stopped when headers were ready —
  before a streamed answer began. A **1,000× understatement**, silently, for the life of
  the endpoint.

**Not measured, and said so.** Tracing overhead has never been measured. Alert rules
exist with no Alertmanager. Both are in the document's "what is not measured" section.

---

## Part 4 — The cluster

**What was built.** kind cluster, 14 services, 24 manifests, Prometheus/Grafana/Loki/
Phoenix, HPA, NetworkPolicy, CronJob backups, restore drill.

**What broke.** Five checks, and the through-line is: **the cluster worked exactly as
configured, and the configuration was wrong.**

- **The backup failed 3 nights running.** Scheduled 02:00 UTC; the PC is off then, so
  Kubernetes ran the missed job at **boot** — starting 13 s after Postgres, before it
  accepted connections. Proven by scaling Postgres to 0 and watching the job wait
  `(1/60)` … `(2/60)` … complete.
- **The autoscalers could never scale.** No metrics-server, so both HPAs read
  `cpu: <unknown>`. Now `3%/70%`.
- **The restore had never been tested.** A drill now restores the newest dump and compares
  row counts against the live database (6 tables, matching).
- **NetworkPolicy, image digests** — verified rather than assumed.

---

## The four through-lines, together

| Part | What was actually wrong |
|---|---|
| Measurement | guards attached one level too low — and a gate that only compares to yesterday |
| Agents | agents answering without the input they needed |
| Observability | the instrument reporting a true number about the wrong thing |
| RAG | quality features that reported success while doing nothing |
| Security | a claim that was true about the function and false about the posture |
| Cluster | correct configuration for the wrong assumption |

Four different surfaces, and in all four the system was **not** failing loudly. It was
returning a plausible answer, a plausible number, or a plausible green dashboard. That is
the theme of the whole project: **the failure mode is not a crash, it is a confident wrong
answer** — and the only defence is measuring the thing twice.

---

## Reading order

1. **This file** — the map.
2. [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) — the largest, and the one with the most numbers.
3. [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) — shortest; what the product actually gets wrong.
4. [`RAG_FINDINGS.md`](RAG_FINDINGS.md) — six findings, and five of them were
   features that reported success while doing nothing — including the CI gate
   that was supposed to catch the first one.
5. [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) — four questions, zero exploits,
   four wrong beliefs.
6. [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) — four findings, one pattern.
7. [`DARK_MODULES.md`](DARK_MODULES.md) — the triage, and the correction to its own premise.
8. [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) — runnable commands, live cluster, and
   a re-audit that corrected one of its own claims.

The [bugs table](BUGS_FOUND.md) is the flat list of all 44 bugs across every part, with the
fix and the proof for each. (It said 39 before 2026-12-13; the table itself has 44 rows,
numbered 1-44 with none missing.)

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

**2. The false sense of security.** All the tests were green. They had to be —
four of the five tests in the critic's test file replaced the real AI with a
fake one that always replied "OK", and then checked that the fake's "OK" came
back as a pass. **The tests were checking the plumbing, not the judgement.**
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

**4. The root bug.** The code treated an **empty reply** from the critic as
**"passed."** When the critic had no evidence to check against, it had nothing
to say, so it said nothing — and silence was read as approval. Worse, one of the
live paths — the non-streaming `@team` route — was calling the critic with no
sources **every single time**, so that route's reviews had never checked anything
against anything.

**5. The honest lesson.** After fixing it, the score was 4 out of 4. Then the
fix itself was tested with an obvious lie and no source — *"Einstein invented the
telephone."* The new rule looks for **numbers**, and that sentence has none, so
the lie still passes. **A fix is only as wide as the case it was written for, and
the only way to know the width is to attack it.**

**What a reader should take from this:** a green test suite is evidence that the
tests ran, not that the check works. The check that matters is the one you tried
to break and could not.
