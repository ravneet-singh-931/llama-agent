# Nightly Agent Evals

`nightly-evals.yml` runs the 60 agent goldens once a day and asks **two separate
questions** of the result:

1. **Is this worse than yesterday?** `--fail-on-regression`
2. **Is this acceptable at all?** `--fail-on-floors`

Both are needed, and the reason is recorded in [`docs/DRIFT_FINDING.md`](../../docs/DRIFT_FINDING.md):
between 2026-11-14 and 11-26 the nightly was **green thirteen nights running**
while the fabrication rate went **6.88% → 12.93%**. No single night was a
regression. The level still got worse.

## When it runs

**`03:17 UTC`, every day.** Off the hour on purpose: GitHub's scheduler queues
every `:00` workflow at once and start times slip by ten minutes or more. A
nightly whose start time drifts cannot be compared to yesterday's start time.

The scheduled run passes no inputs, so it runs **`scope=record`**: all 60 cases
and a saved recording. It is the only run of the day with a whole day's quota
behind it, and a report nobody can reproduce is worth less than a recording
anybody can replay.

## Why it is not a PR check

Every golden is a real model call plus a judge call, so the suite costs minutes
and money and cannot gate a pull request.

The cheap half of the same evaluation **does** gate every PR, in the `test` job
of `main.yml`:

- `python -m evals.gate -v` — routing (**53 cases**) and check logic
  (**18 fixtures**). Pure functions, no model, under a second.
- `python -m evals.run --selftest` — every check against every case with a
  synthetic answer. Free and instant.

Both numbers above are asserted by CI output, not copied from an older run: the
gate prints `53 routes unchanged, 18 check fixtures correct`.

## Setup

One requirement: the repository secret **`GROQ_API_KEY`**.

Without it the job still runs and stays **green**. It emits a warning annotation
(`No GROQ_API_KEY` / *Nightly evals skipped - add the repository secret to
enable them*) and skips the eval steps. A job that goes red because a secret was
never set teaches people to ignore red jobs.

## Inputs (manual runs only)

The schedule passes no inputs. `workflow_dispatch` exposes three:

| Input | Default | What it does |
|---|---|---|
| `fail_on_regression` | `true` | fail when a case regressed vs the baseline |
| `fail_on_floors` | `true` | fail when a run breaches an absolute floor, even with no regression |
| `scope` | `full` | `full` = 60 cases (~50 min) · `smoke` = 12 cases, all 9 categories (~5 min) · `record` = full **and** save a replayable recording |

**On the schedule, scope is `record`** — the run writes a recording so anyone can
replay it later for no tokens. A manual `full` run stays unrecorded.

## Floors (`--fail-on-floors`)

Defined in `evals/run.py` as `FLOORS`. A floor is a level, not a movement:

| Metric | Floor | Fires when |
|---|---|---|
| `pass_rate` | **55.0** | rate drops below |
| `fabrication_rate` | **12.0%** | rate rises above |
| `completeness_pct` | **70.0** | coverage drops below |

`55` sits below the observed 45–78 range on purpose: it is a floor, not a
target. `70` completeness is not an arbitrary number — `summarize()` already
used 70 to mean "massive loss".

## Behaviour matrix

| Situation | Result |
|---|---|
| No `GROQ_API_KEY` | warning annotation, **job green**, nothing else runs |
| Key set, selftest fails | **exit 1** — the checks are broken, fix before spending tokens |
| Key set, preflight refuses (**exit 4**) | nothing was spent. *Preflight refused* warning, **job green** |
| Key set, too few cases graded (**exit 3**) | *Incomplete run* warning, **job green** — the report says the pass rate is not quotable |
| Key set, no previous run | runs the suite, prints absolute numbers, green |
| Key set, previous artifact expired | same as above, with a *No baseline artifact* notice |
| Key set, no regression, no floor breach | comparison table, green |
| Key set, a case regressed | comparison table, **exit 1** |
| Key set, a floor breached with no regression | comparison table, **exit 1** |
| Key set, `compare()` crashes (**exit 2**) | `::error` — a bug in this workflow, not a regression |

Exit codes 3 and 4 are downgraded to warnings by the workflow, not by
`evals/run.py`. The distinction matters: **3 means the run happened and covered
too little**; **4 means nothing ran at all** because the selection could not fit
in one day's quota. Neither is a failed build, and neither may be quoted as a
quality score.

## Why `--pause 25` and a 90-minute timeout

The free tier's per-minute token cap is the binding constraint, not the number of
cases. The figures below are **measured, not estimated**, and they date from
**the 11:09 run in the first week of the nightly, 2026-11** — they have not been
re-measured since, and they are not re-derived on every run. They are pinned by
tests, not by this document: `test_the_nightly_pause_can_sustain_a_full_run`
(`tests/test_evals.py:1065`) recomputes the rate from the workflow's own
`--pause` value every time the suite runs, and fails if the pause drops below
what a 60-case run can afford.

At a 10 s pause: **5,239 tokens per case over 36 minutes = 7,567 tokens/min**
against a **7,000 ITPM** limit — **108% of the cap**, which is why that run lost
its tail to 429s.

A full run is ~314,000 tokens. Sustained under 7,000/min needs **at least 45
minutes**, so the pause has to carry it: **25 s gives ~50 minutes and
~6,300/min**.

The timeout is **90 minutes, not 60**, because a healthy full run is 50–55
minutes and `team-todo-landing` alone can take 300 s. The old cap would have
killed a healthy run exactly as it reached its tail.

The daily cap is **per model**, not per account. A full run after the per-case
token budget needs ~195,500 input tokens against 200,000 — **2.2% headroom** —
which is why `run.py`'s preflight computes the figure **before the first token
is spent** and refuses with exit 4.

## Artifacts

| Artifact | Retention | Why |
|---|---|---|
| `eval-recording-*` | **90 days** | uploaded `if: always()` - a run that hit the daily cap at case 55 still leaves a usable partial recording, and a recording replays for free |
| `eval-report-*` | **30 days** | read by the next night's run, and by anyone asking what that night scored |
| `eval-comparison-*` | **30 days** | the diff output; only useful next to the run it describes |

**The report expires in 30 days, and that is why `docs/DRIFT_FINDING.md` exists at
all.** A metric whose history is deleted monthly cannot be asked whether it
drifted - see C3 in `docs/EVAL_POST_INVENTORY.md`. The 90-day recording is the
part that survives.

## Replaying a recording

This is the strongest property of the nightly: **a report you can re-check
later without spending anything.**

```bash
# The scheduled run writes evals/recordings/<date>-full/ (manifest.json,
# llm.jsonl, tool.jsonl). Download that artifact, then:
python -m evals.run --replay evals/recordings/2026-11-12-full
```

No provider calls, no quota, a few seconds. A miss raises `RecordingMiss`
rather than falling through to the network, so a replay can never quietly spend
tokens or return a different answer under the same name.

**What it proves, and what it does not.** A replay proves the *grading pipeline*
is deterministic: the same answers in produce the same report out. It does not
prove the agent answers well today - the answers are frozen. Replay checks the
measuring stick; the nightly checks the thing being measured. Full detail in
`evals/recordings/README.md`.

A missing directory exits **2** with `No recording at <dir>.`, not a crash.

## Manual run

```bash
gh workflow run nightly-evals.yml --ref main

# a cheap check that everything works, 12 cases:
gh workflow run nightly-evals.yml --ref main -f scope=smoke

# opt out of failing while investigating a known regression:
gh workflow run nightly-evals.yml --ref main -f fail_on_regression=false

# re-run on the last commit and keep the recording:
gh workflow run nightly-evals.yml --ref main -f scope=record
```

## What this file does not claim

The nightly has **never reached 90% coverage** — 0 of the 13 runs in the drift
window did — so a pass rate is always a rate over the cases that ran, and the
report prints both numbers. `docs/DRIFT_FINDING.md` records what that does and
does not let anyone conclude.
