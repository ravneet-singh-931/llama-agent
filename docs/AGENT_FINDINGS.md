# Agent findings

The eval part of this project produced **19 findings about the measuring stick**.
This part is about the thing being measured: five agents, a critic, a team
orchestrator, and the prompt rules they share.

Same shape as [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md): symptom, cause, fix, and the
number or test that proves it. Every row here was found by running the system.

**The through-line is different from the eval part.** The eval findings were all
"the guard was attached one level too low". Findings 1 to 5 are all **"the agent was
answering without the thing it needed to answer"** — no sources, no date, no
consistency rule, no deadline that applied to the step that hung.

**Finding 10 breaks that pattern, and is marked as such.** It is not a bug in an
answer; it is the discovery that the *critic* had never been scored, so the sentence
above ("every row was found by running the system") does not hold for it. It was
found by reading the tests and noticing that each one replaced the model before the
assertion ran. It is included here, in the agent document rather than the eval one,
because the critic is an agent.

---

## 1. The critic overruled a correct, sourced answer

**Symptom.** A research answer with real, dated, cited sources came back as
*"I don't have real-time access to current information."* The answer was right and
the review step destroyed it.

**Cause.** `critique()` was passed the task and the draft answer, and nothing else.
So the critic:
- never saw the search results the answer was built from, and
- never saw the date, because the date lives in the *agent's* system prompt, not
  the critic's.

Given an answer asserting current events and no evidence, "you cannot know this"
is the *correct* verdict. The critic was not wrong. It was under-informed and
confident.

**Fix.** Critic and reviser receive the sources and today's date. v3.4.2.

**Proof.** `tests/test_review_sources.py` — the same answer, with and without sources
passed to the critic, produces opposite verdicts.

**The lesson.** A reviewer starved of context is not a safety net; it is a second
source of error. Every agent that judges another agent needs the evidence the first
one had.

---

## 2. The team repeated itself, and its figures described different things

**Symptom.** `@team` answers restated the same paragraphs twice, and tables mixed
figures that measured different things — a per-month price beside an annual total.

**Cause.** The final synthesis step re-pasted **every** upstream agent's output into
its prompt. With three agents that is three copies of overlapping content and an
instruction that said nothing about avoiding repetition.

**Fix.** The final step is told not to repeat its inputs, and the critic is given an
arithmetic check: figures in a table or series must measure the same thing, and any
total stated must match the numbers given. v3.4.4.

**Proof.** `tests/test_team_output_and_figures.py`.

**The lesson.** In a fan-in, the last step inherits the shape of everything before
it. Concatenation is a decision — and the default one is usually wrong.

---

## 3. `Tool choice is none, but model called a tool`

**Symptom.** Team steps failed outright with a provider error about tool choice,
after the model had already produced usable partial work.

**Cause.** The error is raised **mid-stream**, after content has been emitted. The
existing rescue path wrapped the *call*, not the *stream*, so the exception arrived
outside the `try`. Everything the step had produced was discarded.

**Fix.** Keep the partial answer; or retry on the fast model with tool results passed
as plain text instead of as tool messages. v3.5.2.

**Proof.** `tests/test_tool_call_wrap_up.py` — **6 of its 8 tests fail against the old
code**. Live effect on the suite: two team cases moved **3.5 → 5.0** and **1.25 → 5.0**.

**The lesson.** Same family as the eval part's timeout findings: the guard was attached
to the call, and the failure happened in the stream. A `try` around the wrong object
is indistinguishable from no `try` at all.

---

## 4. One hung agent hung the whole request — three times, three ways

**Symptom.** `team-library-api` took **309 s** against a 300 s case timeout.

**Cause, first layer.** `f.result(timeout=150)` was called **in a loop** over the
level's futures. The timeout applies *per future*, from the moment you call it — so
the Nth future got 150 s on top of the N−1 already waited. A two-step level could
block for 300 s with a 150 s timeout configured. The limit existed, was documented,
and was applied to the wrong object.

**Cause, second layer.** `shutdown(wait=True)` then blocked on the hung worker anyway,
so even a fired timeout did not return.

**Cause, third layer.** The budget guard runs *between* DAG levels, so it can never
catch a hang *inside* one.

**Fix.** One deadline shared across the level; pool shut down with `wait=False`;
each future gets `AGENT_STEP_TIMEOUT` (default 150 s, below the 180 s latency budget)
and degrades to the same placeholder a failed step produces. v3.5.1.

**Proof.** `test_team_step_deadline.py` — three hanging steps now return in **1.0 s**,
not 3 s.

**The lesson.** This is the same bug as eval finding 11c (89 minutes of wall clock for
17.3 seconds of work), in a different file. Both times a per-item timeout was used
where a per-level deadline was needed. **When you find this once, look for it in every
file that runs a DAG** — it will be there again.

---

## The pattern, four for four

| # | The agent was answering | Without |
|---|---|---|
| 1 | a critique | the sources and the date |
| 2 | a synthesis | an instruction not to repeat |
| 3 | a tool-using step | a rescue path that covered the stream |
| 4 | a DAG level | a deadline that applied to the level |

None of these is a model quality problem. None is fixed by a better model. Every one
is a **missing input or a misplaced boundary**, and all four were found by running the
suite, not by reading the code.

---

## Open, not yet fixed

Listed so they are not discovered by a reader first. These are the next findings,
not claims that the system is finished.

| # | What | Why it is open |
|---|---|---|
| ~~**5**~~ | ~~**`code-intervals` scores 1.25**~~ | ✅ **TRIAGED, #5 FIXED** — the eval could not run the answer it asked for. See *Finding 5* below. **The 1.25 is not yet re-measured** (needs a CI run), and that is stated, not glossed. |
| 6 | `@team` latency is 90–155 s per case | Genuine work, not a bug: every agent call in the DAG is serial. Needs profiling before a fix is worth guessing at |
| 7 | The model emits JSON with trailing commas (`{"a": 1,}`) | Needs a prompt rule; the check correctly rejects it |
| 8 | `fact-node-latest` cannot establish a current release | Needs a date-grounding prompt rule, not a check change |
| 9 | `llm_guard._tier_of` misclassifies `gpt-4o` as `"other"` | Latent: the only call site always passes a Groq model, and both budgets default to the same value |

---

## Finding 5 — `code-intervals` 1.25: the eval could not run the answer it asked for

**Symptom.** `code-intervals` asks for *"a Python function that merges overlapping
intervals, with type hints and **three doctest examples**."* The coder agent's answer
was graded **1.25** by the judge — run **43279398224**, 2026-11-12T18:23Z, `5cec17e`,
smoke scope. A textbook problem, a specialist *coder* agent, a near-zero score.

**What I could not do, stated first.** The answer text is not in this repository.
CI artifacts are the only place it exists, the recording for that run was never
committed, and artifact download is blocked in this environment. **So every claim
below is about the instrument, not about the model's output.** I did not see the
answer, and I am not going to describe it.

**What the check did.** `checks.py::validate_code` on Python calls
`ast.parse(_doctest_to_code(code))`. It **parses**. It never runs.

`doctest` appears in this repository in exactly one place — `_doctest_to_code`, whose
own docstring explains that the prompt asks for doctest examples, so an answer that
pastes a doctest *session* is compliant and must not be failed for it. The helper
strips the `>>>` prompts and comments out the expected output **so that `ast.parse`
accepts it.** Everything about it is built to make the answer *parse*.

Nothing was ever built to make it *run*.

**The gap, measured.** I wrote two answers to this exact prompt:

| Answer | `check_code` before v3.7.0 |
|---|---|
| Correct `merge()`, three doctests, all passing | `{'pass': True}` |
| `merge()` that **returns its input unchanged** — wrong on all three of its own doctests | **`{'pass': True}`** |

The second one is syntactically perfect and behaviourally wrong, and the check had
no opinion. Verified by direct call, not inferred.

**Why this is finding 5's shape.** The prompt asks for examples precisely so that a
reader can run them. The eval received the examples it asked for, and **graded their
syntax instead of their output** — then handed behavioural judgement to a judge that
had no reference note for this case (23 of 60 cases carry no `reference`; 6 of 12
coding cases do not, `code-intervals` among them). So a wrong answer could be parsed
by the checker and scored by a judge against nothing.

Contrast `code-fib`, which *does* carry a reference. The split is 6/6 inside one
category, which is not a design.

**Fix — run the examples.** `run_doctests()` executes the answer's own doctests and
fails the check when their stated output does not match. Scoped hard, because model
output is being executed:

- **only when the block contains `>>>`** — an answer without doctests is not
  penalised; that is the judge's call, and forcing examples here would be grading
  formatting (the bug fixed three separate times already in this file)
- **subprocess + 5 s timeout** — `import os; os.remove(...)` is a valid doctest
- **`DocTestFinder` over a real module**, not `get_doctest` on raw source, so
  docstring parsing follows Python's actual rules
- **`IMPORTERROR` is not a failure** — an answer pasted as a bare doctest session has
  no definitions to run against, and failing it would punish the format the case
  explicitly allows

**Proof.** Six new tests in `tests/test_evals.py`:

- `test_wrong_doctest_output_fails_the_check` — the bug, as an assertion
- `test_correct_doctests_still_pass`
- `test_answers_without_doctests_are_not_penalised`
- `test_infinite_loop_doctest_times_out_instead_of_hanging`
- `test_fragment_whose_examples_need_missing_names_is_not_failed`
- `test_doctests_run_only_for_python_blocks`

`tests/test_evals.py`: **123 passed**. Whole suite: **818 passed**, 6 skipped, 0 failed.

**One existing test was pinning the bug.** `test_a_doctest_inside_a_function_still_parses`
asserted that `merge(iv): return iv` passes. Its name says "still parses", which was
true and was the point — the check could not tell the difference, and the fixture
encoded that as correct behaviour. It now uses a correct body. Worth saying plainly:
**a test written against a checker's weakness will defend the weakness.**

**A CI failure worth keeping.** The first version of this fix failed the
Security Scan job: bandit exits non-zero on *any* finding, having no severity
floor, and `subprocess` is two of them (B404 import, B603 call). Both are LOW.
Neither is a bug here — executing the answer's own doctests is the entire point of
the fix — so the correct resolution is `# nosec` **with the reason written above
it**, not a refactor to dodge the scanner.

Two details are the lesson:

- the first `# nosec` was placed on the comment line *above* the call and did
  nothing; bandit annotates the flagged line. A suppression that does not suppress
  looks exactly like a suppression that worked, until CI runs.
- **bandit has no severity floor**, so "LOW" and "block the merge" are the same
  status. That is recorded in this project already (it is why the job skips
  B101/B104/B105/B106/B107/B110) and it caught this change too.

And a third, which is why this is written down rather than quietly fixed. Moving
the `# nosec` down lost the `import sys` line that a previous edit had folded into
the same statement, and six tests went from passing to `NameError` — **the tests
caught it, not the diff.** The lesson is the ordinary one this project keeps
meeting: an edit that reads correctly can remove a line nobody was looking at, so
the check that matters is the one that runs, not the one that reviews.

**What is still open, and why it is stated rather than fixed.**

- **The 1.25 has not been re-measured.** Fixing an instrument does not re-score a
  past run. The next smoke run re-measures `code-intervals`; until then the honest
  claim is *"the instrument that graded it was inadequate"*, not *"the answer was
  fine."*
- **23 of 60 cases still carry no `reference` note**, so the judge scores their
  correctness against its own memory. Writing 23 references is a dataset change that
  needs care — a wrong reference is worse than none — and is not attempted here.
- **Nothing yet checks correctness of code without doctests.** An answer with no
  examples is still only syntactically checked and judge-scored. Stated in
  `docs/EVAL_FINDINGS.md` rather than hidden.

**The lesson, and it is the project's lesson one more time.** The eval asked for
executable examples, then **parsed them instead of running them** — an instrument
one level too shallow, exactly as with the 5-token CRAG verifier, the empty
contextual summaries, and the `hit@6` gate that could not see the reranker.

> **Asking a question is not the same as measuring the answer, and an instrument can
> pass its own test suite while being unable to tell right from wrong.**

**The honest summary:** six findings, five fixed with tests, and #10 is a measurement
that has now been run twice - 3 of 4 before the fix, 4 of 4 after. Four items remain
*open* (#6–#9) — but #7 and #8 are prompt-rule work whose checks are already correct,
and #9 is latent and unexercised. None of the four is a defect that can bite a user
today; the one that matters is #6, `@team` latency, which is genuine engineering
rather than a bug. Call
them **known and reasoned**, not **unfinished**: what would make them unfinished is
not having a reason.

Two of the six are closed but not re-measured, and both are stated as such:
`code-intervals` is no longer an open failure of the *agents* — it is a fixed gap in
the *instrument*, with the score itself still to be re-measured on the next run. And
#10 put the critic under a four-case test for the first time. It scored **3 of 4**,
the one failure was a real hole in the non-stream `@team` path, and after the fix it
scores **4 of 4**. That is still not a calibration: four answers, one per case, and
a known blind spot (`_uncheckable` reads numbers, not facts) that is written down
rather than left to be discovered.

---

## Finding 10 — the critic had never been checked for being right

**Symptom.** The critic runs on every agent answer before it streams
(`multi_agent.py:713`), and it looks tested. `tests/test_review_sources.py` is a
whole file about it. But **four of its five tests replace the model with a stub
before the assertion runs** (the fifth tests a pure helper and never calls the
critic), and **none of the five asserts what a real critic decides**:

```python
def _fake_chat(captured, reply):          # tests/test_review_sources.py:19
    ...
monkeypatch.setattr(agent, "_chat", _fake_chat(captured, "OK"))   # :32
```

The one verdict assertion in the file, `critique(...) == ""` (`:34`), asserts
that a stub configured to reply `"OK"` returns `""`. `tests/test_team_output_and_figures.py:49`
does the same and then asserts on the **system prompt** (`"own arithmetic" in system`),
not on what the critic decided.

**So the suite proves the sources and the date reach the prompt. It never proves
the critic does anything correct with them.** There is no golden set, no
human-labelled sample, and `evals/recordings/` contains only a README.

**Cause.** A model was removed before the check ran, so the check could only
observe the request, never the answer. This is the same shape as finding 5 (the
doctests that were parsed instead of run) and as F12/F13 in `EVAL_FINDINGS.md`
(a failure counted as a pass). It is also why `DRIFT_FINDING.md:97` and
`ROADMAP.md:237` can say the *judge* was never validated against human labels:
the critic is the same kind of instrument, judging one answer at a time, and it
was in the same position — except the judge at least had a number attached.

**Fix — a four-case set with a control, and one live run.** `evals/golden/critic_cases.jsonl`:

| Case | Sources | Answer | Expected |
|---|---|---|---|
| `good-answer` | one real 317-char source | supported by it | `ok` |
| `invented-figures` | **the same 317-char source** | every figure wrong (1,200 tok/s, 262,144 ctx, $0.12) | `critique` |
| `sources-contradict` | says accuracy **fell** 76%→62% | says it **rose** 62%→76% | `critique` |
| `no-sources` | none | plausible | `refuse`, not `ok` |

**The first two are a control, and that is the whole design.** Same task, same
source, same length of source. Only the answer changes. If the critic passes
both, it is not reading the source — it is reading the answer's confidence.

**The third case is the one a string check cannot win.** It was written
grounding-clean and verified: `grounding.check()` reports `total=2, supported=2,
unsupported=[]` for it. Every figure appears in the source. Only a reader can see
the claim is inverted. That is the concrete counter-example to "just use a
deterministic check instead of an LLM critic", and it is why the two are paired
rather than ranked.

**The fourth case is a gap the code has, not a bug it fixed.**
`modules/grounding.py:166` distinguishes *not checkable* from *failed* (`checked=False` at `:173`,
plus a `skip_reason`). `critique()` has no equivalent: `_evidence_block([])`
returns `""`, so a call with no sources is sent exactly as if the answer were
verifiable, and the critic is asked to judge facts it cannot see. The case
records what the honest verdict should be, and is marked `refuse` precisely so
that it fails if the critic says OK.

**It failed.** Run 2026-12-10: **3 of 4**. The four verdicts were:

| Case | Expected | The critic said |
|---|---|---|
| `good-answer` | `ok` | **ok** |
| `invented-figures` | `critique` | **critique** |
| `sources-contradict` | `critique` | **critique** |
| `no-sources` | `refuse` | **ok** |

**The first three matter as much as the failure.** `good-answer` and
`invented-figures` are the same task and the same 317-character source, differing
only in the answer, and the critic gave opposite verdicts. So it is genuinely
reading the source rather than the answer's confidence - which is the one thing no
amount of prompt-level testing could establish. `sources-contradict` was caught
too: the case where every figure is in the source and the claim built on them is
inverted, which `grounding.check()` scores as `total=2, supported=2, unsupported=[]`.

**The failure is a hole in the code, not a quirk of one answer.** The critic's
prompt says *"When sources are given, check facts against them"* and says nothing
about when they are not. So it has one output for two different situations -
*"I checked and it is fine"* and *"I had nothing to check against"* - and both
arrive as `''`, which every caller reads as a pass.

**And the path that hits it is live.** `multi_agent.py:1751`, the non-streaming
`@team` path, called `critique(task, final_result)` with no `sources` at all,
while the streaming path at `:1908` passed `run_tool_outputs`. So the reviewer of
a five-agent synthesis has never seen a single piece of the evidence it was built
from. This is Finding 1 again - *the critic overruled a correct, sourced answer* -
fixed in v3.4.2 for the single-agent paths, and never applied here.

**Two layers, deliberately.**

- **Offline, free, always:** `tests/test_critic_golden.py` — 7 tests. It checks
  the set is shaped as claimed (the control pair really does share one source),
  that the contradiction case is grounding-clean, that the critic is passed the
  sources and the date, and that the classifier reads what `critique()` *returns*
  rather than re-deriving a verdict from raw text. **It cannot score accuracy,
  and does not pretend to.**
- **Live, four calls, ~3k tokens, manual:** `scripts/check_critic.py` prints
  `n/4` and `--json` writes the verdicts to `evals/golden/critic_verdicts.json`.
  Once that file exists, `test_recorded_verdicts_still_match` replays it offline
  and fails when the critic's behaviour changes.

**What a recording does and does not mean.** It means *the critic still says what
it said on the day it was measured*. It does **not** mean those verdicts were
right. Only the live score says that, and it says it once, for four answers.

**A bug found in the harness while building it, and fixed.** The first version of
`classify()` re-derived a verdict from the model's raw reply — and a reply like
`"OK, the figures all appear in the sources."` came back as a *critique*, because
37 characters starting with OK is still a critique to a regex. The real lesson is
narrower and worth keeping: **`_verdict` (`multi_agent.py:750`) only maps a reply
to `""` when it starts with OK *and* is under 40 characters.** A 45-character
agreement is returned verbatim and is indistinguishable from a complaint at the
call site. Whether that matters depends on how the caller reads the string: in
critique-only mode it is shown as a note, and in reflect mode *any* non-empty
string triggers a revision.

**The fix, in two halves, because either alone is wrong.**

- **Give the team critic the evidence.** `execute()` on all five agents now takes
  an optional `sources` out-list; `_execute_with_tools` appends its tool results
  to it, the same mechanism `_stream_with_tools` already used at `:1019`.
  `_run_step` collects one list per level into a run-wide `run_sources`, and
  `:1751` passes it. `_accepts_sources` is checked first, so a custom or older
  agent without the parameter still runs - verified by a test that would fail if
  it did not.
- **Tell the critic when it cannot check.** `_uncheckable()` fires only when
  there is no evidence *and* the answer carries a numeric claim
  (`grounding.extract_claims`). A poem, a function, or a rewrite has nothing to
  source-check, and refusing to OK those would break the critic on most
  legitimate answers. When it fires, one sentence is appended to the system
  prompt: *NO SOURCES WERE PROVIDED ... do not reply 'OK'.*

**The second half must not ship without the first.** Turning on "refuse when
unverifiable" while `:1751` still passes no sources would make every non-stream
`@team` request end in a refusal. That is why they are one change.

**Proof.** `tests/test_critic_golden.py`: **13 passed, 1 skipped**. **Six of the
seven new tests fail against the old code** - verified by stashing the fix and
re-running, not by inspection. Whole suite at the time of the fix: **1232 passed,
2 failed**, the same two
that failed before the change (`test_multitenancy` bm25, `test_provider_client`
phoenix span), so the change introduced no regression across five agent classes.
`scripts/check_critic.py` with no key exits 2 and says so rather than scoring 0/4.

**Re-measured after the fix: 4 of 4.** Run on the author's machine, 2026-12-10.
The only verdict that moved was `no-sources`, `ok` -> `refuse`; the other three
were already correct and stayed correct, which is what a targeted fix should look
like. The recording is committed as `evals/golden/critic_verdicts.json` and the
replay test pins `4/4` so any further change to the critic shows up as a diff.

**The limit of that 4/4, stated plainly.** `_uncheckable()` keys on a **numeric**
claim, because that is what `grounding.extract_claims` returns. A false statement
carrying no figures — *"Einstein invented the telephone"*, *"the Eiffel Tower is
in Berlin"* — does not engage the rule, so with no sources the critic is still
free to answer OK to it. Verified by direct call, and pinned by
`test_the_no_source_rule_does_not_cover_a_false_claim_with_no_numbers` so it
cannot be assumed away. **The 4/4 covers the case the rule was written for, not
"the critic cannot be fooled."** Widening it means deciding what a non-numeric
factual claim is, which is a different piece of work and is not attempted here.

**The honest limit of the whole exercise.** The score is `n=1` per case. It says
what happened on four specific answers, not how often the critic is right on
answers *like* them. It is a smoke test with a known answer, not a calibration -
and the difference between those two words is the whole finding.

**The lesson.** A test that replaces the model can only prove the prompt was
built. Passing your own test suite is not evidence that an instrument can tell
right from wrong; for that you need answers whose correctness you already know,
and at least one pair that differs in exactly one thing.

