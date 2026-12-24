# Changelog

All notable changes to Llama Agent will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Documentation snapshot: 2026-11-10.** Later-dated entries and undated `[Unreleased]`
> notes are preserved as source-reported history; their dates and run, merge, CI, and
> deployment claims were not independently verified in this pass and are not current-status
> claims.

## [Unreleased]

### Shipped (2026-11-15) — PR #50 merged into `main` as `920004d`

42 commits. First `main` CI run (**43718717758**) is **10/10 green** — and it is
the first run that *executes* the Docker and deploy jobs, which are gated on
`refs/heads/main` and merely skipped on pull requests.

That gap mattered: three days of green PRs never once ran those jobs. On `main`
they execute, and the deploy jobs then **skip every step that touches a cluster**
for want of a kubeconfig secret — a green job that deploys nothing. Both facts are
now in `CI_FINDINGS.md`, which had said "skipped on every run" and was measuring
only PRs.

Evidence boundary, stated rather than rounded off: the Docker job **built** three
images and its step reports success, but whether it **pushed** depends on a secret
this environment cannot read (`gh secret list` → 403) and a registry it cannot
reach (`hub.docker.com` → HTTP 000). "The build ran" is proven; "the image is
published" is not.

### Scope (2026-11-15) — frontend tests are out of scope, not deferred

The owner's decision: this repository is presented for its **backend and LLMOps**
work, so frontend behaviour tests leave the roadmap. Six documents called them
"deferred", which reads as work someone forgot to pick up. They now say what they
are: **out of scope by decision**, with the 0-of-34 number left in place — the
number is still true, and hiding it would be the same failure this audit spent
three days documenting.

That changelog entry says `ROADMAP.md` gained a **"Where this stands"** section,
with scoped work finished and six items open *on purpose*. The current roadmap has
since been reorganized under **Work map** and **Open work and unverified claims**;
those sections, not the old heading, are the current documentation entry points.
The entry also reports nightlies against `main`, before the branch's 42 commits.

Also corrected: `AGENT_FINDINGS.md` said "5 fixed, 4 open" without saying the four
are reasoned rather than pending. Latency (#6) is real engineering; #7 and #8 are
prompt rules whose checks are already right; #9 is latent.

### Security (2026-11-15) — refresh-token rotation, and the bypass it exposed

The last open item this audit had recorded as a **product decision**. The owner
asked for it, so it is implemented — a refresh token is now single-use.

**Design: a generation counter, not a denylist.** A JWT cannot be revoked, so
"still valid?" must come from server-side state. A denylist grows with every
refresh forever; a per-user generation is one integer. Each refresh token carries
`gen`; the store holds the user's current generation; rotation increments it, so
every token below it is dead. One read per check, no write on the login path, and
the state is bounded by the number of users. Redis-backed when configured (pod A's
rotation retires the token on pod B), in-process otherwise — with the limit stated
in the docstring: a restart forgets generations, so pre-restart tokens become
valid again until their own `exp`.

Legacy tokens carry no `gen` and are generation 0, so the first rotation retires
them and **nobody is signed out by deploying this**.

**Finding: rotating at `/auth/refresh` alone would have been theatre.** The
identity middleware (`api.py` 775) also mints access tokens from the refresh
cookie. Measured before the fix: a request carrying only a refresh cookie got
`200` from `/auth/me` **and a fresh access cookie**. A rotation check placed only
in the route would have left that second path alive — the same shape this audit
kept finding, a control that is present but not connected. One shared predicate
(`JWTManager.is_stale_refresh`) now guards both. Sabotage R3 restores the bypass
and a test catches it.

**Still open, and now the only part of the finding left: logout does not revoke.**
Rotation retires a token when it is *used*; logout would retire one that has not
been used, which signs out every other tab. One `token_generations.bump(...)` in
the logout handler — a behavioural decision, documented rather than taken.

**The `xfail(strict=True)` did exactly its job.** It failed the suite with XPASS
the moment rotation landed, which is how this changelog got written rather than
the gap quietly rotting. `test_replaying_a_refresh_token_is_currently_accepted`
was inverted to `..._is_refused`, and a third test asserts the replay is refused
on **generation**, not on signature or expiry — a 401 from the wrong cause would
look identical from outside.

`modules/auth.py` **95%**. Suite **1267 passed, 6 skipped, 0 xfailed**. 3/3
sabotages caught. `MY_ERRORS.md` #25: my "two users rotate independently" test
logged in twice with one `TestClient`, so it tested one user twice.

### Fixed (2026-11-15) — seven numbers that had gone stale, and a CI gate that was 11 points low

The findings documents were edited across five parts. Every number in them was
then re-checked against a fresh measurement, and seven that a reader would take
as **current state** were wrong. Historical counts inside part narratives were
left alone: they were correct when measured, and rewriting history would be a
different lie.

**Stale as current state (all corrected):**

| where | claimed | measured |
|---|---|---|
| `README.md` at-a-glance | 842 passed, 78.6% coverage | **1251 passed, 89%** |
| `README.md` body | "1020 tests" | **1251** |
| `README.md` quick start | "842 passed, 6 skipped, 17 deselected" | **1251 passed, 6 skipped, 1 xfailed** |
| `AUDIT_OVERVIEW.md` status | 1070 passed, api.py 64.4%, 85%, 51 test files | **1251, 74%, 89%, 67** |
| `README.md` (×3) | "14 services" | **13** — the table below the heading lists 13 rows |
| `ROADMAP.md` row 7 | "31 manifests, 14 services" | **30 YAML files / 87 top-level `kind:` declarations, 13 services** |
| `KUBERNETES_CHECKS.md` | "All 31 manifests were parsed" | **30 files and 87 top-level `kind:` declarations**; not schema-validated ("31" matched neither) |

**A comment that cited a README it did not have.** `.github/workflows/main.yml`
said the narrower `--cov=modules --cov=api` scope "reads 70%; both are in the
README" — the README documented neither. The workflow comment and the README row
now both state **89% (wide) and 81% (narrow)**, with the warning that they measure
different sets of files.

**One percentage corrected on re-measurement.** `AUDIT_OVERVIEW.md` said the
remaining `api.py` gap is "not mostly error branches (only 18% is)". Re-measured
by parsing `api.py` with `ast` and counting missing lines inside `ExceptHandler`
nodes: **64 of 328 (19%)**. The original 18% (106 of 588) was right when it was
written; both are now stated with their denominators.

**The CI coverage gate was 11 points behind reality: raised 74 -> 85.**
The workflow's own rule is "the floor is set 4 points below the measured value";
measured was 89%, the floor was 74% — set when the repo was at 78.6%. Verified
the new gate both ways: `--cov-fail-under=85` passes (89% actual), and
`--cov-fail-under=95` **fails** with exit 1, so the ratchet is not decoration.
`README.md`, `AUDIT_OVERVIEW.md` and `CI_FINDINGS.md` were updated to say 85.

Coverage moved 88% -> 89% across this audit and never down.

### Security (2026-11-15) — the WebSocket manager and the MCP feature flag

**A corrupt feature-flags file is silently overwritten with the defaults.** The
fallback itself is right and well documented (a bad config must cost flags, not
availability) — but `_apply_defaults()` ends with `_save_flags()`, so the
half-written file that caused the failure is replaced. Because the built-in
defaults ship `enable_mcp_agents: false` while `config/feature_flags.json` ships
`true`, **a corrupt file switches MCP off for everyone** — `/mcp/status` and
`/mcp/tools` return `404 "MCP agents disabled (feature flag)"` — and because the
defaults are now persisted, a restart does not recover. The evidence of what went
wrong is gone too. Recorded, not fixed: never writing on the failure path is a
one-line change somebody should make deliberately.

**A user override cannot rescue a user excluded by rollout.** `is_enabled`
applies the rollout gate *before* the per-user overrides, so
`rollout_percent: 0` with `user_overrides: {"vip": true}` returns `False` for
`vip`. The override — whose entire purpose is "give this one customer the feature
early" — does nothing during a rollout, which is the only time anyone would use
it. Invisible with the shipped config (100%).

Also pinned: `rollout_percent: 0` means "on for anonymous callers" (the check is
skipped when no `user_id` is passed).

**A malformed WebSocket frame closes the whole connection.** `from_json` runs
inside the `try`, so one non-JSON frame produces an "Internal error" and a
disconnect — measured: the heartbeat sent afterwards is never answered. A chat
socket should reject the frame, not the session. Same for an unknown `type`.
Latent: the frontend never opens a socket (`getWsUrl` at `api.ts:423` has no
caller), so the server is live but unreached.

Two latent bookkeeping leaks pinned: `connection_users` never shrinks while any
connection remains (the comment claims the opposite), and `get_online_users()`
reports a stale `connection_count`. Neither is used; `/ws/status` reads
`connection_count`/`user_count`, which are computed and correct — verified.

`websocket.py` 62% -> **96%** (24 tests). `cicd_improvements.py` stays at 56%:
`ABTestManager` and `DeploymentManager` are instantiated nowhere in the
repository, so covering them would prove nothing. **Historical snapshot:** at
this audit part, `mcp_agents_server.py` was 52%; the separate process was not
exercised by that pass, and `modules/mcp_client.py` was 96%. The latest available
local coverage report (using existing coverage data) measures the server at 65%
(117/181 statements, 64 missed) and the client at 100%. All 26
`tests/test_mcp_server.py` tests pass locally. They cover the transport and
validation paths, not live agent/model execution; the server's broader coverage
gap remains open. See `docs/COVERAGE_API.md`.

**11/11 sabotages caught, each verified to change behaviour first** — the lesson
from part D's five no-op sabotages. `MY_ERRORS.md` #23–24: I invented an enum
member that does not exist, and built a "dead socket" that died during `connect`
instead of during the broadcast.

Full suite **1251 passed, 6 skipped, 1 xfailed**; TOTAL **89%**.

### Changed (2026-11-15) — retrieval and the MCP client: a reachability map

Three modules, and the most useful output is not coverage — it is knowing which
code the application can actually reach.

| | reachable from `api.py`? |
|---|---|
| `rag.py::SimpleRAG` | **yes** — built at startup, used by every document route |
| `advanced_rag.py::ReRanker` | **yes** — via `rag_optimizations.py` 557 |
| `advanced_rag.py::AdvancedRAG`, `SubQuestionEngine` | **no** — constructed nowhere |
| `rag_optimizations.py::QueryDecomposer` | **no** — only used by `OptimizedRAG.query()`, which has no caller |

**Finding: the query decomposer produces garbled sub-questions.** Measured:
`"Compare the pricing and refund policy"` -> `"What is the the pricing?"` (double
article) and `"Is it better to call the API and then wait?"` -> `"What is the
then wait?"`. Three defects in ~15 lines: the trigger (`better`, `vs`, `best`…)
is unrelated to the split (on `" and "`); the `f"What is the {x}?"` template
double-counts an article; and `.rstrip("?")` is applied to a fragment rather than
a sentence. It costs one model call per sub-question and `_combine_answers`
renders them into the reply, so a user would read `**2. What is the then wait?**`.
**Latent, not fixed** — `OptimizedRAG.query()` has no caller. Four tests pin the
current output so wiring it up is a deliberate act.

**Finding: `add_text` appends, `add_document` replaces.** Only `add_document` is
used by the app, so this is not a defect today; pinned because routing uploads
through `add_text` would silently double every re-upload.

**Finding: `delete_document(owner=None)` removes every owner's copy** — measured
and *deliberate* (`doc_scope.py`: "admin / maintenance use only"), and
unreachable because `scoped()` always binds an owner. Pinned.

**Before the protocol tests, the MCP client's own logic had not been executed.**
`test_mcp_tool_call.py` (16 tests) tests the route and patches `api.call_mcp_tool`
wholesale, so 18 of the 28 statements in `mcp_client.py` — the bodies of both
functions — had not run in that test scope. The follow-up pass raised coverage from
36% to **96%** (`test_mcp_client_protocol.py`, 12 tests),
including every `getattr` default that turns an optional MCP field into a working
response instead of a 500. The latest available local report now measures
`modules/mcp_client.py` at **100%** (32 statements); see `docs/COVERAGE_API.md`.

`advanced_rag.py` stays at **31%**: its 200 uncovered statements are exactly the
four classes nothing constructs. Raising it further would be effort spent proving
that nothing calls nothing.

**10/10 sabotages caught — but five of my first attempts were no-ops**, which is
the more useful result (`MY_ERRORS.md` #21): two spaces added to a `getattr`, a
mutated comment, a condition patched at the wrong line, and an owner-key change
that preserved the behaviour. A "10/10" is only worth reporting if each mutation
was checked for actually changing behaviour.

Full suite **1212 passed, 6 skipped, 1 xfailed**; TOTAL **88%**.

### Security (2026-11-15) — the Postgres layer: no query had ever been executed

`tests/test_pg_store.py` is 242 lines and 22 tests, and **every one of them ends
with the database down**: the pool raises, the function returns `None`, and the
test passes. That is why chat survives an outage — but it meant not one SQL
statement in `modules/pg_store.py` had ever run under test. A broken owner check
would still return `None` for an unreachable database and every test would stay
green. Coverage 66% → **92%** (`tests/test_pg_store_sql.py`, 13 tests driving the
real functions against a recording pool).

**Finding: a user can write into another user's conversation.** `add_message`
runs `ON CONFLICT (id) DO UPDATE SET updated_at = NOW()` with **no owner
predicate**. Supplying another user's conversation id makes the conflict fire on
their row, and the following INSERT writes your content into their conversation.
Their conversation id is not secret — the default is
`uuid5(DNS, f"llama-agent-default:{user_id}")`, computable from a user id that
appears in their JWT and in frontend URLs.

Checked before calling it a defect: **reading** another user's history is
correctly blocked (`WHERE c.user_id = $2`), so this is a **write-only integrity
defect** — content injection into a conversation you cannot read, plus bumping
its `updated_at` so it jumps to the top of the owner's sidebar. Recorded, not
fixed: the fix is an owner predicate on the conflict clause and belongs with the
product decision.

Also recorded: the auto-title is a separate non-atomic statement, and the message
ordering's tie-break is a random UUID (redundant — removing it changes nothing).

**5 of 6 sabotages caught.** The one that first survived is `MY_ERRORS.md` #20:
I asserted the *conversation* argument of a four-argument INSERT while the
sabotage broke the *message id* — a test that pinned one quarter of the contract
and looked like it pinned all of it.

Full suite **1179 passed, 6 skipped, 1 xfailed**; TOTAL **88%**.

### Security (2026-11-15) — the module that decides, not just the routes

`api.py` reached 74% and was called done, which left `modules/security_hardening.py`
at **67%** — a worse place to stop, because what remained there was defences
rather than print statements. It is now **88%** (`tests/test_security_hardening.py`,
29 tests).

- **`CSRFProtection` is dead code.** Not imported by `api.py`, not called
  anywhere, not tested. The app is still protected — by `samesite="lax"` on every
  auth cookie (`api.py` 823, 967–984), which is the right defence for a
  same-origin frontend and is explained in a comment there. Documented, not
  changed; a guard test fails if someone later wires the class in, so it cannot
  become "covered" without being exercised.
- **Upload filenames have no length bound — measured.** A 300-character name
  uploads successfully (200, file written); 5000 characters fail at 400, but from
  Starlette's multipart parser, not from our validation. Most filesystems cap a
  name at 255 **bytes**, so a multibyte name can overflow and surface as a 500
  mid-upload. Recorded with the measurement; the test asserts current behaviour
  and says to invert it when a limit is added.
- **The traversal defence is over-determined.** Sabotage proved six of
  `sanitize_filename`'s seven defensive lines can be removed without breaking
  anything, and one is load-bearing: `lstrip(".")`, without which `.htaccess`
  survives. Both facts are now tested.
- Redis degradation is asserted rather than assumed: a lockout from one replica is
  seen by another; a failed Redis read/write falls back to the local mirror and
  never raises into a login request; `REDIS_URL` set with nothing listening still
  locks out.

**8 of 9 sabotages caught; the ninth survived correctly** (a redundant line).
Full suite **1166 passed, 6 skipped, 1 xfailed**; TOTAL coverage **88%**.

Three of my own errors recorded in `MY_ERRORS.md` #17–19: asserting a PII policy
the code deliberately does not have, stubbing away the code under test, and
building a sabotage that could not happen and briefly reporting it as a defect.

### Added (2026-11-15) — the documents that explain the project, not just its bugs

The findings docs described **what was broken**. Nothing described **what the
code is**, so a newcomer had no way in. Four documents now do:

- **`GLOSSARY.md`** — every term the code and docs use, defined, each naming
  where it lives: RAG, chunk, embedding, grounding, citation, orchestrator, tool
  round, MCP, ticket, brute-force store, shared state, lifespan, `journey`,
  `xfail`. Several were used throughout without ever being defined.
- **`FILE_MAP.md`** — all 39 modules, all 6 frontend routes, 62 test modules,
  each in a line taken from the module's own docstring.
- **`REQUEST_FLOW.md`** — one `POST /chat`, step by step through real line
  numbers: who is asking, input screening, retrieval, the three routing paths,
  post-checks.
- **`RUNNING_TESTS.md`** — the CI command with the reason for every flag, plus
  the traps that actually cost time here (global brute-force store, the Phoenix
  tracer, a blocking read that hangs instead of failing).

**Three inaccurate claims found and fixed while writing them:**

1. `README.md` said `tests/` holds **23 modules**; it holds **62**.
2. The README tree listed **10 of 39** modules, silently omitting `rag.py`,
   `pg_store.py`, `redis_store.py`, `pii.py`, `grounding.py` and 24 others. It now
   points at `FILE_MAP.md`.
3. `docs/README.md` said "my own **thirteen** mistakes"; there are 16.

**One real behaviour documented, not changed:** `/chat/stream` reports a mid-stream
failure as an ordinary `data:` line carrying an apology, **not** as
`event: error` (`api.py` 2136, 2197, 2221). A client waiting for an error event
type would wait forever. Verified by reading all three handlers.

All four documents were checked against the code rather than written from
memory: file counts, 12 line-number citations, 44 module references and every
relative link were verified.

### Added (2026-11-14) — the WebSocket ticket's Redis branch and token fallback

- `tests/test_ws_ticket.py` (9 tests) proved that a socket takes its identity from
  the ticket and never from the URL path. It could not reach the two branches a
  deployment actually uses: **the Redis ticket store** (which is what lets a
  ticket issued by one replica be redeemed by another) and **the `?token=`
  fallback**. Both are now covered; the ticket block in `api.py` is at **0
  missing lines** (was 10).
- Verified rather than assumed: with Redis configured the ticket is written to
  Redis and *not* kept in memory; a ticket redeems **exactly once** (three
  attempts: record, `None`, `None` — `pop_json` is `GETDEL`, so the replay
  protection is real); an invalid token closes the socket with `1008`; and
  connecting to `/ws/somebody-elses-id` with your own token still gives *your*
  identity.
- **A test of mine hung instead of failing**, and fixing it took three attempts:
  `ws.receive_text()` blocks forever when the server never closes, and
  `asyncio.wait_for` does not interrupt it because starlette's receive is not a
  cancellable await. It is now a worker thread with a 5s ceiling plus a
  main-thread close in `finally`, so the sabotage fails in ~2s. Recorded in
  `MY_ERRORS.md` #16, including the caveat that teardown still stalls in the
  sabotaged state.
- 4 of 4 sabotages caught. `api.py` coverage 73% → **74%**; full suite
  **1137 passed, 6 skipped, 1 xfailed**.

### Added (2026-11-14) — the auth routes, and a refresh token that never dies

- **`/auth/refresh` had never executed in any test.** `tests/test_auth.py` covers
  `modules/auth.py` thoroughly (53 tests) but never calls the routes. The whole
  auth block in `api.py` was 26 uncovered lines; it is now **0**.
  `tests/test_auth_routes.py` (14 tests + 1 `xfail`) covers register/login failure
  branches and audits, the brute-force counter and lockout, every refresh path,
  logout, and the internal-failure mapping (503 for an outage, 500 for a bug).
- **FINDING (pinned, not changed): the refresh token is never rotated and cannot
  be revoked.** Measured: the same refresh token refreshes successfully three
  times in a row, and a token copied before `POST /auth/logout` still refreshes
  after it. Nothing records issued tokens, so there is no revocation list. A
  leaked refresh token is usable for its full 7 days, and killing it means
  rotating the JWT secret, which signs everyone out. Recorded three ways:
  `xfail(strict=True)` for what we want (it fails the suite the day rotation is
  added), an assertion of the current behaviour, and a test naming the logout
  limitation. Changing it is a product decision - rotation signs out every second
  client sharing a token and needs a store the app does not have.
- **FINDING (pinned): two refreshes in the same second return a byte-identical
  access token.** JWT `iat`/`exp` are second-granularity. Harmless, but it makes
  "the token changed" a flaky assertion, so it is recorded rather than
  rediscovered by a future failing test.
- Sabotage caught a weak test of mine: asserting the session still worked after a
  refresh passed even with `_set_auth_cookies(...)` replaced by `pass`, because
  the *old* access token was still in the cookie jar. The test now asserts on the
  response's `set-cookie` header. (`MY_ERRORS.md` #15.)
- 8 of 8 sabotages caught. `api.py` coverage 71% → **73%**; full suite
  **1131 passed, 6 skipped, 1 xfailed**.

### Fixed (2026-11-14) — the Agent Team dashboard reported zero tasks, and there was no fallback at all

- **`/agents/stats` showed `tasks_handled: 0`** after three successful
  `coder_agent` calls, and the in-memory counter capped at `1`. Root cause was
  not the counter arithmetic: `_load_shared_dict` gated Redis *and* the local
  copy on one call, returning the caller's **newly built empty dict** whenever
  Redis had no value. Every caller passed a fresh one, so with Redis down there
  was no fallback at all — while the comment at `api.py:102` claimed the
  in-process copy was used and "behaviour is unchanged when Redis is down".
  The comment described an intention the code never implemented.
- **Fix:** one helper, `_shared_state(name, key)`, returns Redis' dict when it
  answers and otherwise this process's own copy on `app.state`. Both the writer
  (`_record_agent_usage`) and the reader (`/agents/stats`) go through it.
  Measured: the counter now accumulates 1 → 2 → 3, the dashboard reports 3, and
  with Redis present the store holds the total and the local copy is untouched.
- On a **cold Redis** the first call seeds the store from the local copy, so a
  replica that has just started joins the running total instead of restarting at
  zero. Pinned by a test, with a note that my first version of it asserted the
  wrong number and had to be corrected.
- 6 of 6 sabotages caught, including one for the `if key not in AGENT_KEYS`
  guard, which had never executed in any test.
- 3 new tests; `api.py` coverage 70% → **71%**; full suite **1116 passed, 6 skipped**.

### Added (2026-11-14) — the MCP tool-call path, and a dashboard that reports zero

- **`/mcp/tools` had two tests and both asserted `401`.** The successful call,
  the `504` timeout, the `502` mapping, the `HTTPException` passthrough and the
  whole circuit breaker had never executed. `tests/test_mcp_tool_call.py` (13
  tests) covers all of them against a fake MCP client: no network, no LLM.
- **The route needed no changes.** It was correct and unproven. Measured and now
  pinned: the breaker opens after 3 consecutive failures and then fails fast
  without calling the client, a success resets the count, a timeout is a `504`
  (not `502`), a deliberate `HTTPException` is not rewritten, and the feature
  flag returns `404`.
- **Ordering worth knowing:** authentication runs *before* the feature flag, so an
  anonymous caller on a disabled `/mcp/tools` gets `401`, not `404`. Both cases
  are pinned because the handler reads as if the flag came first.
- **`_MCP_TOOL_TO_AGENT` is not an allowlist.** It only decides which dashboard
  counter to bump; an unknown tool name is forwarded verbatim. Pinned as the
  current contract rather than endorsed.
- **Real defect found and recorded:** the Agent Team dashboard shows
  `tasks_handled: 0` after real dispatches. `_record_agent_usage` writes
  `app.state.agent_stats` *from* an empty shared dict instead of merging into it,
  so the in-memory count caps at 1 and `/agents/stats` (which reads the shared
  dict) reports 0. Pinned by a test asserting the current wrong behaviour, so
  fixing it fails loudly. Not fixed here — it changes a number a user reads and
  wants its own sabotage pass.
- Also settled the second coverage artifact of this audit: `api.py:2846` is
  reported unexecuted but demonstrably runs (proven by substitution).
- 13 new tests; 8 of 8 sabotages caught. `api.py` coverage 67% → **70%**; full
  suite **1114 passed, 6 skipped**.

### Fixed (2026-11-14) — `/chat` and `/chat/stream` disagreed, and "hello" was eating real questions

- **Four divergences between the two chat routes**, each measured before it was
  fixed. The chat box calls `/chat/stream`; `/chat` is the other implementation of
  the same interface. `remember` accepted three forms on one route and only `=`
  on the other, so the route users were on **refused two of the three forms its
  own usage text advertises**. `recall my name` resolved to `user's name` on
  `/chat` only. A failed `recall` was prefixed with a checkmark
  (`"✅ nothing-here: I don't remember..."`) because `FactMemory.recall()` returns
  a *truthy message string* on a miss, not `None`. And `/chat/stream` had no
  greeting branch at all. Each behaviour now has one shared helper
  (`_parse_remember`, `_parse_recall_key`, `_recall_reply`, `_is_greeting`) and
  `tests/test_chat_route_parity.py` posts the same message to both routes.
- **The greeting check was a raw substring test**, so any message containing the
  letters `hi`, `yo` or `sup` was answered with "Hello! How can I help you
  today?" instead of being answered: `can you help me write a function`,
  `do you know python`, `explain this code to me` and `summarise this week` all
  hit it, and the model was never called. Matching is now whole-word and
  whole-message, so `hi there` still greets and `hi, write me a function` does not.
- **The streaming greeting yields to an explicit agent choice.** The first version
  of the branch ran before the UI override, so picking "Coder Agent" and typing
  `hello` returned the canned greeting and the agent never executed. Caught by an
  existing `test_multitenancy` test.
- **`tests/conftest.py` faked `run_agent_stream` with `async def`**, but the real
  function is a sync generator consumed on a worker thread. Iterating an async
  generator there is a `TypeError`, so every journey test that reached the general
  streaming path failed — and that path was therefore untested by the fixture.
- 31 new tests; 8 of 8 sabotages caught by a named test. `api.py` coverage
  64.4% → **67%**; full suite **1101 passed, 6 skipped**.

### Added (2026-11-14) — the agent and @team streaming bodies, and the startup re-index

- `test_chat_slo_metrics.py` posted to `/chat/stream` with `agent=` and `@team`, but
  only asserted that the **counters** moved. The whole streaming body ran
  unexecuted. 16 tests now cover it (`tests/test_agent_stream_branch.py`,
  `tests/test_team_stream_branch.py`): tool events routed to the reasoning view
  instead of into the answer, the `### Name` team headers, which text is actually
  persisted, that only agents which ran are recorded as used, the `@team` prefix
  stripped from the task, the empty-answer guard on both routes, the failure paths,
  and the critic note being reasoning rather than reply text.
- The startup **uploads re-index loop** had never executed. 6 tests
  (`tests/test_uploads_reindex.py`): files re-added when missing, already-indexed
  files skipped (otherwise every restart re-embeds the whole library at cost), an
  unowned legacy file reported and never indexed, one unreadable file not aborting
  the walk, a missing directory tolerated, and a subdirectory not passed to
  `add_document()`.
- `api.py` **61.9% → 64.4%** (46% when the audit started).
- **Dead code measured, not assumed:** the agent branch's second
  `_redactor.flush()` looks like an `UnboundLocalError` (`streamed` is a team-branch
  local) but is unreachable — `flush()` empties the buffer, verified by flushing
  twice. Recorded by a test rather than deleted.
- **Two of my own test errors, caught by the sabotage step:** `@coder x` is not the
  routing syntax (`@Coder Agent x` is), and patching `api.SimpleRAG` patches a name
  that does not exist because the lifespan imports it *inside* the function — the
  patch must target `modules.rag.SimpleRAG`. The first version of all six re-index
  tests silently tested the real class.
- Sabotage-verified: 13 separate sabotage runs, each caught by a named test.

### Added (2026-11-14) — WebSocket tickets and startup degradation, both untested at the security boundary

- **The WebSocket ticket had no tests.** A browser cannot send an `Authorization`
  header on a handshake, so the credential travels in the query string — where it
  lands in proxy logs and `Referer` headers. The mitigation is a short-lived,
  single-use ticket. Neither property was tested: changing `pop` to `get` makes
  the ticket replayable, and trusting the `/ws/{user_id}` path segment would let
  **any user connect as any other** — both silently, with every existing test
  green. 9 tests in `tests/test_ws_ticket.py`; the identity test asserts **which
  user id was bound**, not merely that a connection opened.
- **Startup degradation had no tests.** The design promise is that a dead database
  produces memory-only mode, not a boot loop. Verified for `init_db()` raising,
  `get_db_manager()` raising, and a broken `OptimizedRAG` falling back to
  `SimpleRAG` — including that startup does **not** print
  `✅ Database initialized` after a failed init, since an operator trusts that line.
- `api.py` **58.7% → 61.9%** (46% when the audit started).
- **A test-isolation bug found this way:** `test_a_fresh_boot_serves_the_endpoints
  _the_frontend_calls` passed alone and failed in the full suite with **429**. The
  rate limiter is a process-wide singleton keyed on client IP and every request
  shares the TestClient's address; it now resets the counters, as
  `test_conversation_isolation.py` already had to. A test that passes alone and
  fails together is not flaky — it is sharing state it did not declare.
- Sabotage-verified: path-wins-over-ticket → 1 fail, replayable ticket → 1,
  expiry ignored → 1, `/ws/ticket` unauthenticated → 1, uncaught `init_db` → all 5
  startup tests, false success message → 1, no `SimpleRAG` fallback → 1.

### Fixed (2026-11-14) — the general chat route had no empty-answer guard, and /chat/stream had no tests

- `/chat/stream` had **133 unexecuted lines** — the largest untested block in the
  codebase, on the path every user touches. 14 new tests in
  `tests/test_chat_stream_branches.py` drive the real app with only
  `run_agent_stream` faked. `api.py` **55.5% → 58.7%**.
- **Fixed:** the team route and the agent route both guard against an empty model
  answer; the **general** route — the one a plain "hello" takes — did not. A model
  that streamed nothing produced a stream with no answer text and a `[DONE]`, which
  the browser renders as an empty bubble with no explanation, and mirrored an empty
  assistant message into the history. Same guard and message as the other two routes
  so `chat_outcome()` classifies it identically. The test fails on the old code.
- **Recorded, not fixed:** when `run_agent_stream` raises, the client gets the two
  preamble frames and then nothing — no error event, no `[DONE]`. The agent route has
  an `except` that emits a readable message; the general route has none. The test
  asserts the current behaviour and **fails when the gap is fixed**, so the record
  cannot go stale.
- Sabotage-verified: removing `[DONE]` fails 2 tests, removing the new guard fails 1,
  bypassing the budget refusal fails 1, disabling the duration cap fails 1, and
  skipping the PII redactor fails 1.
- One measurement mistake corrected: I reported lines 2144–2145 as never executing
  because the coverage JSON said so, then found that replacing 2145 with a `raise`
  **broke the test** — they do run. Coverage output is not evidence; a failing test
  is. Recorded in `docs/COVERAGE_API.md`.

### Docs (2026-11-14) — the audit had no entry point, and four of its thirteen parts had no document

- **`docs/README.md`** — an index for all 15 findings documents. There were 13 documents
  and nothing that said which to read, in what order, or why.
- **`docs/AUDIT_OVERVIEW.md`** — the whole 13-part audit on one page, in order, with a
  verdict per part and the numbers attached. The original working record
  (`AUDIT.local.md`, 630 lines, 13 parts) was **deleted and never replaced in `docs/`**,
  so the audit trail for parts 1–13 existed nowhere in the repository.
- **`docs/CODE_QUALITY.md`** — parts 3, 4, 5 and 8 had no document at all: over-engineering,
  wiring, silent exception handlers, and the two feature-flag systems.
- **`docs/CI_FINDINGS.md`** — eight pipeline findings. The job that installed a different
  dependency set than the image, the test that asserted nothing, the smoke test calling a
  deleted method, and the deploy gate that was **deliberately** left skipped.
- **`docs/MY_ERRORS.md`** — my own nine mistakes, kept on purpose. Calling a working Docker
  job decorative; repeating "mostly error branches" when it was 18%; sabotaging the first
  of five identical lines and reading the pass as a weak test.
- `docs/ROADMAP.md` gained rows 9–15 and no longer claims every part is done.
- Three claims in the new documents were **wrong on first write and corrected by checking
  them**: a deleted test cited as if it existed, `api.py:457` (actual: `:476`), and
  103 lines (actual: 104). Test names cited are now verified against the files, and
  `docs/` has 0 broken links.
- README: the test count said **839**; the measured number is **1020**.

### Added (2026-11-14) — conversation CRUD was untested, and that is where a silent data leak would live

- `create_conversation`, `get_conversation`, `delete_conversation`,
  `list_conversations`, `get_memory`, `clear_memory`, `get_facts` and
  `delete_fact` had **no tests at all**. 10 new tests in
  `tests/test_conversation_isolation.py` boot the real app and check that one
  user cannot read, delete or list another user's conversations, memory or facts
  — and that an unknown id is a 404, not a 500.
- **Corrected a claim I had been repeating:** the remaining `api.py` gap is
  *not* "mostly error branches". Measured, only **18% (106/588)** of the missing
  lines are inside `except` blocks; the other 482 were untested features. Both
  numbers are in `docs/COVERAGE_API.md`.
- `api.py` **51.1% → 55.5%**.
- The `journey` fixture moved from `tests/test_e2e_journey.py` into
  `tests/conftest.py`, so other files can boot the same real application instead
  of hand-building a fake one.
- Verified by sabotage, not by assertion: dropping the owner scope in
  `get_conversation` fails 4 tests, removing the inner ownership check in
  `memory.delete_conversation` fails 1, removing `except HTTPException: raise`
  fails 2, and un-scoping `/facts` fails 1.
- Two sabotages initially "passed" and both were instructive. `delete_conversation`
  re-checks ownership internally, so there are **two** layers and the inner one
  is the load-bearing one. And `replace(old, new, 1)` patched the **first** of
  five identical `get_all_facts` lines — a different handler — so the code was
  never changed. A sabotage that does not change the code proves nothing.

### Added (2026-11-14) — database migrations, and a schema trap that would have bitten on a real deploy

- **`create_all` was the only schema tool, and it cannot add a column.** It
  creates missing *tables*; it never alters an existing one. Reproduced: add a
  field to a model, run `create_all` against a database that already has the
  table, and the field is silently not created. A release adding a column to
  `users` would start cleanly, log `✅ Database initialized`, and then fail every
  query reading that column — at request time, in production.
- Alembic was **already a pinned dependency with no config and no import**:
  installed on every build, used by nothing. It is now configured
  (`alembic.ini`, `migrations/`) with a baseline generated from the real models.
- The database URL has **one source of truth**: `alembic.ini` leaves
  `sqlalchemy.url` empty and `migrations/env.py` calls
  `modules.secrets.resolve_database_url()` — the same function the app uses.
- `init_db()` now **adopts** a pre-existing `create_all` database (stamping it at
  the baseline) instead of re-creating it, applies migrations, and falls back to
  `create_all` with a loud warning if Alembic is unavailable. A test inserts a
  row first and asserts it survives adoption.
- Fixed while wiring it: Alembic's `fileConfig` **disabled every existing logger**
  in the process, so booting the app and then initialising the database silently
  killed all application logging. Now `disable_existing_loggers=False`, with a
  test. Also fixed: `init_db()` leaked `ALEMBIC_DATABASE_URL` into the process.
- 13 tests in `tests/test_migrations.py`. **Verified on SQLite only** — Postgres
  is untested here, and that limit is stated in `docs/MIGRATIONS.md` rather than
  glossed.

### Added (2026-11-14) — the first end-to-end test: does signing up and asking work?

- `tests/test_e2e_journey.py` (7 tests): register → log in → `/auth/me` →
  upload a real file → list it → ask about it → chat → log out, against the real
  FastAPI app with its real lifespan, middleware, cookies, auth and per-owner
  document scoping. Only the LLM is faked, at its narrowest point.
- **Nothing tested this before.** Every part was individually proven; the
  assembly never was. `api.py` route coverage **46% → 51%**.
- The test found four wrong assumptions while being written (register needs
  `email`; `/auth/me` nests the user; three separate `get_db_manager` bindings;
  and **`register` also sets cookies, so a register-then-login test was passing
  on registration's cookies** — login could have been entirely broken). The
  guard test now clears cookies between the steps and fails if login stops
  setting them.
- It also caused a **test-pollution bug that was fixed**: booting the lifespan
  installs a global OTel TracerProvider, which silently broke
  `test_provider_client`'s span assertion in the full suite while passing in
  isolation. `phoenix.otel.register` is now stubbed in the fixture. Details in
  `docs/E2E_JOURNEY.md`.

### Changed (maintenance audit #15, step 2) — `api.py` split, document cluster

- **658 lines left `api.py`**: 23 functions and 19 constants covering document
  routing, retrieval, answers and citation checks moved to
  `modules/doc_answers.py`. All 23 are AST-identical to the originals.
  `api.py` 3,373 → **2,776 lines**; all 39 routes unchanged. Names are
  re-exported from `api`, so `from api import answer_from_documents` and
  `api.is_document_question` keep working for the 11 files that use them.
- **Deleted write-only dead state.** `app.state.doc_followup` was assigned in
  three places and read in none (all reads go through Redis). Removed with the
  extraction; the comment claiming it was "kept in app.state for speed" was
  untrue.
- **Fixed a regression introduced by the move itself:** `_bump_doc_generation`
  kept writing to a `_doc_generation` dict that had moved, leaving two copies.
  Uploads would have bumped the dead copy, so a re-uploaded document could still
  be answered from the 10-minute answer cache. Now one counter, one home, and a
  guard test that fails if they are ever split again.
- `BoundedLRUCache` moved to `modules/api_utils.py` (it was declared in `api.py`).

### Changed (maintenance audit #15, step 3) — request identity

- `_guest_uid`, `_request_uid` and the guest-cookie names
  (`GUEST_COOKIE`, `_GUEST_ID_RE`, `_guest_id_ctx`) moved to
  `modules/doc_identity.py`. `api.py` 2,776 → **2,772 lines**; 39 routes
  unchanged; 929 tests pass (+17).
- `_guest_id_ctx` is **imported, not copied**: `identity_middleware` writes it
  in `api.py` and `_request_uid` reads it in the new module, so a second copy
  would reset every anonymous visitor's identity on each request and silently
  lose their documents and history. Guarded by an identity (`is`) test.
- `_user_rag` did **not** move — it reads `app.state.rag`.

### Fixed (deep pass, 2026-11-14) — a corrupt flags file could stop the app from starting

- **`config/feature_flags.json` was read without a guard, at import time.**
  `feature_flags` is constructed when `api.py` is imported, so any exception
  while loading that file was an exception during `import api` — the service
  simply did not start. Three ways to trigger it were reproduced against the
  real entry point: truncated JSON (a partial write, disk full, or a pod killed
  mid-save), `{"flag": true}` instead of an object, and a string
  `"rollout_percent"`. The first needs no hand editing at all.
- Loading is now guarded: a bad file logs the reason, applies the built-in
  defaults, and records `load_error`. The loaded value is validated as an object
  of objects. `is_enabled()` tolerates a malformed entry instead of raising
  inside a request handler, and `_save_flags()` is best effort so a read-only
  container filesystem cannot break `set_flag` or startup. A feature flag exists
  to let you change behaviour **without** a deploy; it should never be able to
  prevent one.
- Known but unchanged: the import-time save still writes into the current
  working directory rather than next to the source. That is a deployment
  decision, not a bug fix; recorded in `docs/DARK_MODULES.md`.

### Added (deep pass, 2026-11-14) — tests for two surfaces that had none

- **Historical zero-test gap:** `mcp_agents_server.py` was at 0% coverage at the
  start of this pass, despite `docker-compose.yml` and `k8s/mcp-server.yaml` running
  it as a separate service. The initial 18 tests covered imports/tool registration,
  DNS-rebinding protections, the timeout backstop, and internal-error redaction.
  Follow-up: all 26 `tests/test_mcp_server.py` tests now pass locally; the latest
  available report (using existing coverage data) is 65% (117/181 statements, 64
  missed), and the latest report for `modules/mcp_client.py` is 100%. See
  `docs/COVERAGE_API.md`.
- **The reranker's keyword fallback** — the path taken whenever the ONNX model
  is missing — was untested (`advanced_rag.py` at 27% coverage, `_fallback_rerank`
  unreached). 10 tests.

### Changed (maintenance audit #15, step 4) — streaming helpers, and the untested PII boundary

- `_redacted_stream`, `_reasoning_sse` and `_mirror_message` moved to
  `modules/api_utils.py`. `api.py` 2,772 → **2,735 lines**; 39 routes unchanged;
  **950 tests pass** (+21).
- **These three had no tests at all** — 0 direct references, 0% coverage of the
  moved block. `_redacted_stream` is the *output* half of the PII boundary: it
  stops a model from echoing an SSN or card number from an uploaded document to
  the browser. That path was completely unverified. It now has 21 tests,
  including the case the function exists for — a card number split across two
  streamed chunks must still be redacted whole.
- Verified by sabotage: removing redaction fails 4 tests, dropping the final
  flush fails 2, and replacing the holdback with per-chunk redaction (which
  leaks a split number) fails 2.

### Security (maintenance audit, 2026-11-13)

- **A 7-day refresh token authenticated requests as a 30-minute access token.**
  `get_current_user` checked `payload["type"] == "access"`; `authenticate_user`
  did not. Both verify the same signature with the same secret, so the long-lived
  credential — the one you must persist to stay logged in, and therefore the one
  most likely to leak — was accepted wherever the short-lived one was required.
  Measured before the fix: `authenticate_user(refresh_token)` returned the user.
  After: **401**. Both paths now require `type == "access"`.

- **Any password over 72 bytes returned a 500 instead of being refused.** bcrypt
  raises beyond 72 bytes rather than truncating, and `RegisterRequest` allows
  `max_length=128`, so a 73-character password passed validation and then raised
  inside `hash()`. Multibyte text hits it sooner: 19 emoji is 76 bytes. Rejected
  now at the edge with a 400 naming the overflow — **not** truncated, because
  truncating would silently make a long password and its 72-byte prefix the same
  password.

- **A corrupt stored hash crashed login.** `bcrypt.checkpw` raises
  `ValueError("Invalid salt")` for a non-bcrypt value (corrupt row, half-migrated
  column); login returned 500 instead of refusing. `verify_password` now returns
  `False` for an unusable hash or an over-long password — an auth check that
  raises is a 500, one that returns `False` is a rejected login.

- **The password length requirement could be skipped.** `check_strength` required
  `score >= 4` of five checks, so any single check could be the failing one —
  including length. `"aA1!"` (4 characters) passed. Unreachable through HTTP
  because `min_length=8` also applies, but it left a weaker second gate for any
  caller using `UserManager` directly. Length is now a hard requirement.

  Three of these lived in **four copies** of the bcrypt calls (`PasswordManager`,
  `User.verify_password`, and two module-level helpers). They are now one
  implementation in `modules/database.py`.

  **`modules/auth.py` coverage 53% → 93%** across 61 new tests (register, login,
  refresh, profile lookup, API-key create/validate/expire, the four FastAPI
  dependencies, and the HttpOnly-cookie path). Suite 847 → **908 passed**.

### Fixed (maintenance audit, 2026-11-13)

- **The log module was a second metrics system, and rewriting two files per
  request.** `AgentLogger` kept a running `metrics.json` — `total_queries`,
  `total_tool_calls`, `avg_response_time`, `popular_tools` — rewritten on every
  request, after re-reading the whole `interactions.json` to append one line. Two
  of those fields could never be true: `total_tool_calls` and `popular_tools`
  were incremented by looping over `tools_used`, and every caller passes `[]`. The
  rest were per-process copies of events Prometheus already counts (the same
  defect as the `PerformanceMonitor` counters, one layer down).

  The log files stay — Prometheus counts events, it cannot tell you what a user
  said in the request that broke. `metrics.json`, `_load_metrics`,
  `_save_metrics`, `get_metrics`, `get_popular_tools` and both per-request metrics
  rewrites are deleted. The one number worth keeping is now **derived from the
  error log itself** (`get_error_count()`), so the count and the list can never
  disagree. `/metrics/json` returns process health plus that count;
  `get_agent_health()` prints uptime and the error count.

- **A firing alert printed three times and was delivered nowhere.** Three
  "notification channels" (`slack_`/`email_`/`webhook_notification`) only printed,
  and all three were registered on `alert_manager` at import. A missing channel is
  visible; a printing channel looks like delivery in a config review, while stdout
  is already where `check_alerts` prints. Deleted rather than implemented: real
  delivery needs a webhook URL, retries, and somewhere for its own failures to go.
  `add_notification_channel()` stays as the hook.

- **The SLA monitor reported "met" for a service that had just errored.** The
  error rate divided by successful requests only and returned `0` when there were
  none — so a service whose *first* request failed read `0% errors, met: true`.
  Measured before the fix: one error and no successes gave `current=0.0,
  met=True`. The denominator is now attempts (responses **+** errors); the same
  case reads **100%, not met**.

  > A divide-by-zero guard that returns zero chooses "perfect" as its fallback.
  > For a badness metric the neutral element is the worst value, not the best.

  Suite 846 → **847 passed**. Bandit, flake8 and pip-audit (all CI-exact) clean.

### Changed (maintenance audit, 2026-11-13)

- **Two sets of books for the same request, and a health check whose verdict improved
  the more it was polled.** `PerformanceMonitor` kept its own `request_count` /
  `error_count` beside the Prometheus counters that `prometheus_middleware` already
  increments for every request. They could never agree: the hand-written ones had 2
  and 4 call sites (chat + MCP only), so every validation error, rate limit and
  unhandled 500 elsewhere reached Prometheus and nothing else.

  Worse, `/health` derived `status` from that ratio, and `/health` is the k8s
  **liveness, readiness and startup probe** (`k8s/api.yaml`). Probe traffic therefore
  dominated the denominator on a quiet system, so the error rate *fell* the more the
  probe ran — **the health endpoint reported better the more often it was checked,
  including while failing.** The counters were also per-process while the API runs 2–10
  replicas, so each pod reported its fraction as if it were the total. The repo had
  already settled this argument for per-user spend (`prometheus_metrics.py`: *"two
  replicas reported two different totals and a restart erased both"*).

  Request and error counting now has one owner: Prometheus, scraped from `/metrics`.
  `PerformanceMonitor` keeps only `start_time` and reports `status`, `uptime_seconds`
  and `uptime_human`. `total_requests`, `total_errors` and `error_rate` are gone from
  `/health` and `/agents/stats`; the dashboard cards that displayed them now show
  replica-shared data. Seven call sites removed; one test rewritten to assert the
  fields are **absent**, not merely uncounted.

  Considered and rejected: reading `REQUEST_COUNT._value.get()` into `/health` — a
  Prometheus registry is per-process, so that replaces a per-pod number with a
  differently per-pod number.

- **Four of five in-app alert rules could never fire.** `AlertManager.rules` read
  `error_rate` (the feed publishes `failure_rate`), `daily_cost` (spend lives in
  Prometheus' `cost_summary()`), `uptime_percent` (the feed has `uptime_hours`) and
  `memory_usage_percent` (nothing measured memory — `psutil` is not a dependency).
  `.get(key, 0)` turned each absence into a benign default, so `check_alerts()` returned
  `[]` and **a dead rule was indistinguishable from a healthy system.** The one rule
  that worked was pinned by a test that hand-fed it the key production never sends.

  `high_error_rate` now reads `failure_rate`; the cost and memory rules are deleted
  rather than re-pointed (spend is already covered by `llama_agent_llm_cost_usd_total`;
  re-pointing `high_cost` at `total_cost` would alert on cumulative lifetime spend
  against a daily threshold). Both call sites now build their input through one
  `_alert_metrics()` helper merging the business feed with the cost summary.

  New test `test_every_alert_rule_reads_a_key_that_is_actually_published` reads the
  published keys out of the real feed builder via `inspect.getsource`, so the drift
  cannot recur silently.

  Also deleted: `MetricsData` and `HealthStatus` in `frontend/src/types/index.ts`, which
  described fields the API has never returned (`requests_last_hour` exists in no
  backend file) and had zero importers.

  Suite 844 → **846 passed**, coverage 81.94% → **82.01%**.

- **CI's own inline Python was untested, and it broke.** Removing
  `PerformanceMonitor.track_request()` turned the **Integration** job red while the full
  local suite stayed green, because the method's only caller was an inline `python -c`
  block inside `.github/workflows/main.yml` — code no pytest test executes. The first fix
  was also wrong (escaped double quotes inside a double-quoted `python -c` are stripped
  by the shell: `NameError: name 'status' is not defined`).

  New `tests/test_deploy_routing.py::test_inline_ci_python_snippets_actually_run` extracts
  that step from the YAML with PyYAML and runs it through `bash -e -c`, the way CI does.
  Verified by reintroducing the quoting bug and watching it fail identically.

  A third CI failure followed from the same root cause, this time in the guard itself:
  `B607` because it called `bash` rather than `/bin/bash`. It was invisible locally
  because the local bandit invocation excluded `./tests` while CI runs `bandit -r .`
  with no exclusions. Verification now reproduces the CI commands exactly — same bandit
  tree, same 11 `pip-audit` ignores, same `flake8 --select`.

### Changed (maintenance audit, 2026-11-13)

- **Every silent exception handler now names what it loses. 59 handlers across 19 files.**

  The audit had recorded 32 `except Exception: pass` handlers. Scanning the AST found
  **60** whose body is a single `pass` or `continue` (100 matched a looser "swallows the
  exception" heuristic; the other 40 `return`, append to a failure list, or re-raise, and
  are not silent). 41 of the 60 had no comment at all.

  All 60 turned out to be deliberate fallbacks — telemetry must not fail a tool call, a
  dead WebSocket must not stop a broadcast, a corrupt metrics file must fall through to
  empty defaults. **The behaviour was right; the code did not say so.** `except: pass` is
  textually identical to a handler written to make a red test go green, so no reviewer and
  no `git blame` could tell the two apart.

  New `modules/silent.py` provides `degrade(what, exc)`, which logs at DEBUG and — the
  point — takes `what` as a **required argument**, so the explanation cannot be dropped by
  a formatter or an edit. `STRICT = True` raises `DegradedError` so tests can assert a
  fallback was taken. Control flow is unchanged everywhere.

  59 converted; the one left is `evals/run.py`'s `queue.Empty` timeout, which is normal
  control flow rather than a lost capability.

  `tests/test_degrade.py` (10 tests) covers the helper's contract, fires two real degraded
  paths through the real classes, and adds an **AST census test** that fails on any new
  undocumented `except: pass` — so this cannot regress. Suite 834 → **844 passed**;
  coverage 81.81% → **81.94%**.

### Removed (maintenance audit, 2026-11-13)

- **The Streamlit legacy UI, and everything that existed only for it. ~1,900 lines.**
  `app.py` (1,202), `mcp_client_helper.py` (230 — the stdio MCP client, whose only
  consumer was `app.py`), `k8s/web.yaml` (Deployment + Service on 8501), the compose `web:`
  service, the `streamlit==1.66.1` requirement, `AppConfig.streamlit_port`, nginx's
  `web_backend` upstream and `/streamlit/` location, the k8s ingress `/streamlit` path, the
  networkpolicy rule for 8501, and the tests that covered the deleted client.

  Next.js is the only UI. The two MCP clients were never duplicates — one is SSE over the
  network (`modules/mcp_client.py`, used by `api.py`, kept) and the other is stdio spawning
  a subprocess (`mcp_client_helper.py`, used only by `app.py`, deleted) — so removing the UI
  settled that question too.

  **Coverage 78.63% → 81.81%**: deleting untested code raises the ratio.

  Three tests failed correctly on the deletion (`test_deploy_routing.py` pinned images for
  the `web` workload, `test_rollout_strategy_fits_single_node[web-1-0]`,
  `test_nonroot.py` read `web.yaml`) and were updated to the three remaining workloads. The
  env-var test added earlier the same day caught `APP_CHAT_MAX`, `MCP_CALL_TIMEOUT` and
  `POSTGRES_HOST` becoming unread — three `.env.example` entries that were live an hour
  earlier.

  Also deleted: `TestClientToolMapping`, which hardcoded the agent-name mapping and
  asserted against its own copy — changing the real mapping would not have failed it.

### Fixed (maintenance audit, 2026-11-13)

- **31 unused local variables, 7 of them real dead assignments.** CI lints with
  `--select=E9,F63,F7,F82`, so `F841` had never been checked. Twenty-four were
  `except Exception as e:` bindings where `e` is never read (dropped). Seven were worth
  reading rather than deleting:
  - `modules/security.py` computed `cutoff_minute` in `_cleanup()` and `cutoff_hour` in
    `_is_rate_limited_memory()`, and used neither. `_cleanup()` prunes to one hour, which
    is why `_is_rate_limited_memory()` can count the hour window with a bare `len()` —
    both facts are now comments, because the next reader would suspect an off-by-a-window
    bug. Verified after the edit: 3/min blocks on the 4th request, 3/hr blocks on the 4th.
  - `modules/rag_optimizations.py` assigned `answer` on both branches of the CRAG block
    and never read it. Removing it exposed that the fallback to `results[0]` had been
    deliberately removed earlier and explained in a comment; the assignment was a leftover.
  - `websocket.py` bound `connection_id` from `connect()`, but `disconnect()` takes the
    socket and user id, so the id was never used.
  - `app.py` (twice) and `llama_agent1.py` constructed a memory/fact store in functions
    that never touched it.

- **111 environment variables the code reads, 37 documented — now 120 and 120.**
  Extracted every `os.getenv` / `os.environ` read from the source rather than from a
  hand-kept list: `.env.example` named 37 of the 111, so 74 live knobs —
  `AGENT_PARALLEL`, `AGENT_REFLECT`, `AGENT_LATENCY_BUDGET`, `MCP_TIMEOUT`,
  `STREAM_MAX_DURATION`, `RATE_LIMIT_RPM`, `LLM_PROVIDER_CHAIN` among them — changed
  runtime behaviour and appeared in no file a user would look at. Every one is now in
  `.env.example` with its call-site default, and grouped by subsystem.
  Nine more are read through a variable-name indirection that a `getenv` grep cannot
  see (`model_tiers.py` maps a provider to its env-var *names*; `multi_agent.py` builds
  the name in a local variable), and `SSL_CN` is read by
  `config/nginx/ensure-cert.sh` rather than Python — all documented.
  `tests/test_env_documented.py` fails in **both** directions now: a variable added to
  the code without a `.env.example` line, and a `.env.example` line nothing reads.

- **`database_improvements` 678 lines → 103, and an import-time side effect with it.**
  `MigrationManager`, `BackupManager`, `ConnectionPool`, `QueryOptimizer` and
  `create_initial_migrations` had **zero** references in any non-test file; only
  `DatabaseHealthCheck` is wired (`api.py:457`, from `/health`). Three of them had
  module-level singletons that ran `os.makedirs()` in `__init__`, so merely importing the
  module created `backups/` and `migrations/` in the working directory — on every process
  start, in every container. Verified before and after in a fresh temp directory. A test
  now imports the module with a temporary cwd and requires it to create nothing.
  File coverage 29% → 74%, repo total 68% → 70%.

- **CVE-2026-126360 in `opentelemetry-api` 1.45.1.** The Security Scan went red on a
  dependency `requirements.txt` never named — `opentelemetry-api` arrived transitively
  through `opentelemetry-instrumentation-fastapi`, which is how it drifted to a
  vulnerable version without anyone choosing it. Not a one-line bump: `opentelemetry-sdk`
  1.45.1 pins `opentelemetry-api==1.45.1` exactly, and the instrumentation package
  0.66b1 pins `opentelemetry-semantic-conventions==0.66b1`, which sdk 1.45.2 requires at
  0.66b2. All three move together — instrumentation-fastapi 0.66b2, api 1.45.2, sdk
  1.45.2 — and `opentelemetry-api` is now pinned explicitly so the next advisory has a
  line to bump. `pip-audit`: no known vulnerabilities, 14 ignored (unchanged).


Five defects found by reading wiring rather than names — each one a control that
looked functional and was not. Every fix carries a test that fails when the fix
is reverted.

- **CORS reflected any origin while sending credentials.** Development ran
  `allow_origins=["*"]` with `allow_credentials=True`. Starlette does not emit a
  literal `*` there — it reflects the caller, so
  `Origin: https://evil.example` came back as
  `access-control-allow-origin: https://evil.example` **with**
  `access-control-allow-credentials: true`, which browsers accept. Any page a
  developer visited could make authenticated cross-origin calls to their local
  API. Both environments now list origins explicitly; the frontend never needed
  the wildcard, since it reaches the API through a same-origin `/api` rewrite.
  Found while making the test below stop being vacuous.

- **`test_cors_headers_present` could not fail.** It built a list of middleware,
  discarded it, printed `✅ CORS middleware configured`, and passed. Removing
  `CORSMiddleware` from `api.py` left it green, and the README cited it as the
  CORS proof. It now asserts the middleware is registered, that origins are
  non-empty, that `*` is never combined with credentials, and that the expected
  methods and headers are allowed — and it fails with `assert []` when the
  middleware is removed.

- **The `integration` CI job did not install what the image installs.** It
  hand-listed five unpinned `pip install` lines while the `test` job used
  `requirements.txt`, so it tested the newest `mcp<2` instead of the pinned
  `mcp==1.30.0` — the job named "Test all modules import" could stay green while
  the image broke. It also installed the standalone `fastmcp`, which nothing
  imports and which `test_version_and_deps.py` asserts is not a dependency. One
  line now: `pip install -r requirements.txt`.

- **Seven of the eight shipped feature flags were read by nothing.**
  `config/feature_flags.json` carried `enable_advanced_rag`,
  `enable_phoenix_tracing`, `enable_caching`, `enable_rate_limiting`,
  `enable_websockets`, `enable_file_upload` and `enable_beta_features`, each with
  zero `is_enabled(...)` call sites anywhere. Setting them to `false` changed
  nothing. Three of those names also exist in a second flag system
  (`modules/config.py::FeatureFlags`, from `FEATURE_*` env vars), so there were
  two knobs per concept and neither gated the behaviour. The seven are deleted;
  `enable_mcp_agents` stays because it is genuinely read. A new test fails if a
  flag is ever configured that no code asks about.

- **Declared fact limits were enforced nowhere.** `validate_fact_key` and
  `validate_fact_value` sat under `MAX_FACT_KEY_LENGTH = 100` /
  `MAX_FACT_VALUE_LENGTH = 1000` and were called from no code at all.
  `POST /remember` was capped by its Pydantic model, so the limit looked live —
  but six other call sites build a fact from a free-text chat message
  (`key, value = content.split("=", 1)`), where the message cap is **10,000**
  characters. The limits are now enforced in `FactMemory.remember()`.

- **`modules/services.py` deleted** — 84 lines, zero importers, zero references.
  Its only caller was `tests/test_enterprise.py::test_services_singleton`, a test
  whose entire purpose was to import it. `broadcast_message`, `get_online_count`
  and `reload_config` were dead in the same way and are gone too.

- **`upload_document` wrote to disk on the event loop.** A synchronous
  `open(...).write(...)` inside `async def` stalls every other in-flight request.
  The cap is 10 MB so the stall is short, but the very next line already
  offloaded its work. Now `await asyncio.to_thread(...)`.

Tests: **833 → 839 passing**, 6 skipped, 17 deselected.

### Changed

- **The scheduled nightly records, and asks whether it can finish first.** The
  cron runs `scope=record` (all 60 cases, plus a replayable artefact) instead
  of `full`. Both run the whole suite; only one leaves something a stranger can
  re-run. The guard that asserts the nightly is not silently shrunk to `smoke`
  now reads the scope default and what it selects, rather than grepping for the
  literal `SCOPE="full"` — it fired on this change, which was correct
  behaviour on the wrong axis.

- **`run.py --preflight`, before a token is spent.** A full run needs ~195,500
  input tokens after the per-case budget and the cap is 200,000 **per model,
  per day** — 2.2% headroom. That number was being discovered at case 55.
  The estimate is category-aware (7 @team × 9,000 + 53 × 2,500), because a
  flat average reproduces the pre-budget figure and predicts a failure that no
  longer happens. A run that cannot fit now exits 4 with the arithmetic and
  three options; `--force` overrides. Under 10% headroom it prints a warning
  rather than letting a green "fits" imply the run is comfortable.

- **A partial recording is usable.** If the run dies at case 55 the previous
  behaviour left `llm.jsonl` with content and **no manifest** — and without the
  recorded date every reply in it is unreplayable, because the date is part of
  every system prompt. The manifest is now written as soon as the date is
  stamped, carries `"complete": false`, and the upload step runs on `always()`
  so a capped night still produces an artefact.

- **`docs/RAG_FINDINGS.md` — the largest module finally has findings.** `rag_optimizations.py`
  is 1,703 lines, the biggest file in the project, and had zero recorded findings while
  holding the best before/after numbers in the repo. Five findings, each traced to code:

  * the "cross-encoder reranker" was keyword overlap — a three-deep backend fallback where
    the last entry always succeeds, so PyTorch never being installed was invisible;
  * Corrective RAG never rejected anything: a 5-token verifier budget spent on hidden
    reasoning returned an empty string, which parsed as "supported". The same 100-token
    bug emptied the contextual chunk summaries for 6 of 7 documents;
  * the semantic cache served answers to different questions at cosine distance 0.3 —
    "Team plan cost" got the Team plan rate limit. Now 0.05 plus matching numbers;
  * a 65 KB upload returned 502 because a *question asked earlier* made the reranker
    reserve ~940 MB that onnxruntime never gave back.

  It also publishes the retrieval table with its three negative results: hybrid search
  adds nothing measurable over vector search on this corpus, and the reranker does not
  change whether the right passage is in the top 6 — only its position.

  Four of the five findings are features that reported success while doing nothing.
  That is the eval part's lesson moved down a layer: the system was confident and wrong,
  not broken and loud.

- **v3.6.0 — the RAG gate could actually be blind, and now it says so.** `main.yml`
  gated retrieval on `hit@6` alone, and `hit@6` is 35/38 in all three setups in the
  README table — so the gate passed identically with the reranker installed and with
  it silently fallen back to keyword overlap, reproducing R1 one level up in CI.
  Three floors now: `hit@6 >= 0.89` (reachability), `hit@1 >= 0.75` and
  `MRR >= 0.82` (ranking, the numbers the reranker moves), plus `--require-reranker`
  failing the run unless the live backend is ONNX. `gate_sensitivity()` re-runs the
  gate for each setup as if it were deployed and the job summary prints which setups
  would pass — a gate that is blind now reports its own blindness in every run.
  `evals/rag_eval.py`, `.github/workflows/main.yml`, `tests/test_rag_eval.py`
  (**29 passed**, six new, one of which reproduces the old gate's blindness).

- **`docs/SECURITY_FINDINGS.md` — four questions, four wrong beliefs.** The last part
  to be written, and the only one that started from questions instead of findings.

  * **S1** is the one that matters. The README said, in two places, that the input
    sanitizer runs on `/chat` but not on `/chat/stream` — and the frontend only ever
    calls `/chat/stream`. Read literally that says the path users take is the
    unhardened one. The opposite is true: containment (`PROMPT_INJECTION_GUARD` +
    `<<UNTRUSTED_DATA>>` delimiters) is on **both** paths, and on tool results
    (`agent_tools.py:559,610`) and on every `@team`/`@research` task
    (`multi_agent.py`, 15 sites). What the main path actually lacks is the
    **injection auditor**: an attempt against the path carrying web and document
    content leaves no entry in the audit log. An audit blind spot reported as a
    containment gap, on the wrong endpoint.
  * **S2** closed: `doc_scope.py` cannot reach another user's document because
    isolation is enforced at the store query, not in the wrapper — and RAG eval's
    cross-user leak check runs in CI on every push (0 leaks).
  * **S3**: the SSRF guard holds, including redirects; DNS rebinding is a stated
    caveat, not a silent one.
  * **S4** open: `cites_file` checks that the right *filename* was produced, not that
    the cited chunk supports the claim. A citation is a pointer, not evidence.

  The README's security table and both limitation bullets were rewritten to say what
  the skip costs. A limitation stated precisely can still teach a false belief.

- **v3.7.0 — the eval runs doctests instead of parsing them.** `code-intervals` asks
  for "three doctest examples"; `validate_code` called `ast.parse` on them and never
  executed a line. `doctest` appeared in the repo in one place, `_doctest_to_code`,
  whose whole purpose was to make a pasted session **parseable**. Measured: a
  `merge()` that returns its input unchanged — wrong on all three of its own examples
  — came back `{'pass': True}`.

  `run_doctests()` now executes the answer's examples and fails the check when their
  stated output does not match. Scoped: only when the block contains `>>>` (answers
  without examples are the judge's call, not this check's), a subprocess with a 5 s
  timeout (model output is being executed), and `IMPORTERROR` is not a failure (a bare
  doctest session has nothing to run against).

  Six tests, one of which is the bug. One existing fixture —
  `test_a_doctest_inside_a_function_still_parses` — asserted that the broken
  `merge()` passes, because that was the checker's behaviour. It now uses a correct
  body. **A test written against a checker's weakness will defend the weakness.**

  `docs/AGENT_FINDINGS.md` finding 5 states plainly what is still open: the 1.25 has
  not been re-measured (fixing an instrument does not re-score a past run), 23 of 60
  cases still carry no `reference` note for the judge, and code without doctests is
  still only syntax-checked.

- **v3.8.0 — the nightly no longer fails on a number it already refused to publish.**
  Scheduled runs 43362383328 (35/60 graded) and 43151721574 (41/60) both went red at
  "Compare against yesterday" while manual runs passed. `summarize()` had correctly
  marked those reports `status: "inconclusive"` and printed *"the raw pass rate 55.0
  is NOT a quality score"* — and `compare()` never read the field. Ungraded cases
  count as not-passed, the pass rate fell, and *"pass_rate is a headline metric
  moving the wrong way"* turned it into a regression.

  `compare()` now reads `status` from **both** sides and returns `regression: False`
  when either run is inconclusive, printing `Verdict: inconclusive (coverage)` and
  the graded rates it refused to use. The CLI exits 0 through the same branch
  `incomparable` already used. Seven tests, the first of which is the bug; a real
  regression at full coverage is still caught, and a pre-v3.8 report with no `status`
  field keeps its old meaning.

  `docs/EVAL_FINDINGS.md` finding **20**, and one new row in the scope table.

- **Observability finding 4 — tracing overhead, measured at last.**
  `OBSERVABILITY_FINDINGS.md` ended with an honest sentence: *"the claim 'traced' is
  verified; the claim 'traced cheaply' is not."* That sentence was the finding.

  Measured: **~5 µs per span**, linear from 2 to 51 spans. A real 13-span run costs
  **+64 µs**, which is **0.003%** of a 2 s answer. And the question that mattered
  more than the average — what happens when Phoenix is *down* — came back the right
  way: with a full queue and no collector, OTel **drops** spans (`Queue full,
  dropping Span`) rather than blocking the caller. Median span creation 0.028 ms.
  **A monitoring outage costs traces, not latency.**

  One number is deliberately *not* claimed: an early run suggested a dead collector
  costs more than a healthy one, but varying the exporter timeout made the "faster"
  setting cost more, which cannot be real. That measurement was noise; the per-span
  figures survived because they are a slope across five span counts. The doc says so
  instead of rounding it into the table.

  `tests/test_tracing_overhead.py` — 3 tests, ceilings set ~10× the measurement
  because a tight timing bound on shared CI is flaky and a flaky timing test gets
  deleted. One test pins **drop-not-block**.

- **`docs/DARK_MODULES.md` — and a correction to its own premise.** Eleven modules
  (2,928 lines) had zero mentions in any findings document, and the conclusion *"2,928
  lines nobody has looked at"* was reasonable and **false**: every one is imported by
  live application code. The dark-module count was built by grepping prose and reported
  as if it measured exposure. **"No document mentions it" is not "nothing uses it."**

  The narrower finding that survived: of **61 public names**, **23 are never referenced
  outside their own file** (38%), and **13 of those have no test either**. Largest
  block is `database_improvements`, where 546 of 678 lines are dead — migrations,
  backups, a connection pool and a query optimiser for an application that uses
  SQLAlchemy and managed Postgres. `cicd_improvements` carries an A/B test manager and
  a deployment manager that nothing constructs. `citations` is three quarters dead,
  which adds a detail security finding S4 did not have: *the checks that never ran were
  not failing silently — they were never wired up.*

  Deliberately **not deleted** in a docs commit: 546 lines of unreachable code is a
  code change, not a triage, and deleting plausible planned work is the owner's call.
  What changed is that every dead name is now listed instead of assumed absent.

- **`DARK_MODULES.md` quoted an instruction that `ROADMAP.md` never contained.** Found
  while checking whether the roadmap could be deleted: it is cited by two documents, so
  deleting it would have broken seven citations — but checking those citations turned up
  something worse than a dead link.

  `DARK_MODULES.md` opened with *"`ROADMAP.md` listed them ... with one instruction: 'for
  each: test it, or delete it, or state in the README that it is unexercised'"* and later
  *"`ROADMAP.md` carries the table and a single instruction for the close-out step."*

  **Neither sentence is in `ROADMAP.md`, and `git log -S` finds no commit where it was.**
  The roadmap row said only *"still with zero findings"* — no next step attached. The
  instruction was written into the document and then attributed to the file. It is a good
  instruction, which is why it was followed; it was just **mine, not the roadmap's**.

  This is the failure that document exists to describe — **a claim that reads as though it
  was checked because it carries a citation** — happening inside the finding itself. Both
  passages now say so, in place, rather than being quietly reworded.

  The `SECURITY_FINDINGS.md` citation of the same file **was** accurate: it quotes the
  heading *"From security (not yet investigated — these are questions, not findings)"*
  verbatim, and that heading still exists. The roadmap is kept, and the citation is noted
  at both ends.

- **ROADMAP brought up to date, since it is now permanent.** Every row says DONE except
  publishing (the user's decision, not outstanding work). Security was still marked
  **"NEVER EXPLORED"** with 0 findings after `SECURITY_FINDINGS.md` had shipped; agents
  still read "4 fixed, 5 open" after the fifth fix; the dark-module section still carried
  the retired premise. Also corrected in four documents that had *copied* the old counts
  into their own index tables: **18 → 19** eval findings (four places), **"4 fixed, 5
  open" → "5 fixed, 4 open"**, **5 → 8** cluster checks, and `KUBERNETES_CHECKS.md` read
  **20** for the eval — the highest finding *number*, not the count, which is the exact
  confusion documented at the top of `EVAL_FINDINGS.md`.

- **The app now starts with no LLM key — because it used to die before opening a port.**
  Found by doing what a stranger does: clone and start it.

  `llama_agent1.py` ended key loading with `raise SystemExit(...)` **at import time**, and
  `api.py`'s lifespan imports that module. So uvicorn imported the app, the import raised,
  and the process died **before a socket existed**: no `/health`, no `/docs`, no readable
  error — a container that exits, three of them, because API, web and MCP all mount
  `groq_api_key`.

  A fresh clone has no `secrets/` (gitignored), and the common way to create the file leaves
  it **empty** — `get_secret` returns `""` for that, so "I made the secret file" and "there
  is no key" were the same state, and both crashed.

  The historical note says **828 tests missed it** because tests importing `api` set
  `GROQ_API_KEY` first, and CI exported `test_key_for_ci`. That is a source-recorded
  explanation of the then-current test setup, not a present test count or a suite result
  reproduced in this pass.

  The checked-in implementation now allows startup without a configured key, reports the
  key state in `/health`, and guards `/chat`, `/chat/stream`, and `/documents/ask` with
  503 responses (`llama_agent1.py`, `api.py`). The tree contains
  `tests/test_boot_without_key.py`, whose subprocess tests assert startup and route behavior.
  This pass did not execute those tests or verify a live process. The source note's claim
  that restoring `SystemExit` failed 4 of 5 tests remains historical; the related
  `tests/test_recording.py` behavior was not independently re-run either.

- **Three smaller ones from the same audit.** `CONTRIBUTING.md` still told contributors to
  `git remote add upstream .../ravneet-png/...` (404 — same dead org as the README last
  PR). `modules/routing.py` re-imported `deque` inside a method (F811, invisible to CI's
  gate which selects only E9/F63/F7/F82); `tests/test_enterprise.py` re-imported
  `MagicMock`. **F811 is now 0 repo-wide.** And the README's *"102 style warnings"* was
  **2,970** — now stated with the honest split: 606 trailing whitespace on blank lines,
  **217 non-whitespace**.

- **README rewritten against the artefacts, and it was carrying ten stale or false claims.**
  Every one was checked against the file that owns it, not against another sentence in the
  README. The two that matter most were **outside the prose**:

  - **The `git clone` command and the CI badge pointed at `ravneet-png`**, an org that does
    not own this repo and returns 404. Anyone following the Quick Start failed at step 1, and
    the badge at the top of the page was a broken image on every render. Both now point at
    `ravneet-singh-931`.
  - **`## Known limits` still said `chromadb` and `phoenix` run on `:latest`.** They have
    been digest-pinned for some time; the security section was contradicting the manifests.

  The rest were counts that had drifted: **730 → 828 tests**, 30 → 39 test modules, 38 → 39
  bug rows, "four parts" → seven, eval findings 18 → 19, agent findings "4 fixed / 5 open" →
  **5 fixed / 4 open** (backwards), cluster checks 5 → 7.

- **The bugs section's own arithmetic did not add up.** It claimed *"Rows 19–39: 21 rows"*
  and then partitioned them as 18 + 2 + 2 = **22**. A reader who counted would have been
  right to distrust the table. The partition is now 17 + 2 + 2 = 21, and the correction is
  stated in place rather than quietly recomputed.

- **There is no Finding 16.** `EVAL_FINDINGS.md` numbers 15 → 17. It was reserved for a
  candidate that got merged into 15, and the renumber never happened. Rather than renumber
  17–20 and invalidate ~20 cross-references across four files, the gap is now documented at
  the point a reader would hit it, with the honest count (**19**) stated everywhere.

- **README now audits itself.** A new *"seven parts, and what backs each one"* table gives
  every part's document, finding count and proof type, so a reader can check the one claim
  the project actually makes. A closing section states what the seven documents have in
  common and then lists what is honestly **not** done — @team latency, the unvalidated
  judge, the five open findings, the single-node cluster, the eleven tag-pinned images.

- **`docs/CASE_STUDIES.md` had the same drift**, and contradicted itself in adjacent
  paragraphs: "the project in four parts" above a seven-row table, and *"18 findings, 16 of
  them in the harness"* above its own row that said 20. Both now read 19 / 17 / seven.

- **`docs/KUBERNETES_CHECKS.md` re-audited — and one of its own claims was wrong.**
  A later source note reports no cluster was available and that 31 manifests (89 resources)
  were parsed. The fresh static inventory in `KUBERNETES_CHECKS.md` finds
  30 YAML files and 87 top-level `kind:` declarations; that text count is not a validated resource
  count. Treat the earlier "six of seven checks stand" as source-reported history, not a
  current check result. The header correction remains described below.

  The earlier `## Still open` sentence said *"the backups are on the same disk as the
  database (losing the disk loses both)."* That physical-disk claim exceeds the repository
  evidence: the manifests declare separate 5Gi and 10Gi PVCs, and the CronJob comment
  describes the backup PVC as separate from the data PVC. Neither the YAML nor the comment
  establishes the physical disks or failure domains.

  A later source note describes a one-node lab and seven `ReadWriteOnce` PVCs; the
  current cluster topology remains unknown. The current checked-in tree
  has no `StorageClass` manifest. If both claims were backed by storage on the same node,
  a node-disk failure could affect both; the current cluster's storage behavior is unknown.
  The corrected scope is in [`KUBERNETES_CHECKS.md`](docs/KUBERNETES_CHECKS.md).

  The earlier non-root count included the legacy `web`/Streamlit Deployment. The current
  static scan finds `runAsNonRoot: true` in the three app manifests, metrics-server, and
  node-exporter; this is manifest text, not an admission result. The current image inventory
  has 15 references: 13 tag-based and two digest-pinned (Chroma and Phoenix). Those counts
  do not establish registry contents or a running cluster.

  No live `kubectl` check was performed during this documentation pass; cluster-dependent
  results above remain historical reports.

- **`docs/CASE_STUDIES.md` — the index the project was missing.** Four parts, four
  findings documents, one headline number each, and the through-line that connects
  them. The README now links it first, because until now a visitor had to find the
  interesting material by scrolling past 400 lines of bug table.

- **`docs/AGENT_FINDINGS.md`** — the agents part, four findings fixed and five stated
  as open. Every one is "the agent was answering without the thing it needed": a
  critic without the sources, a synthesis without a no-repeat instruction, a
  tool-using step whose rescue path wrapped the call and not the stream, and a DAG
  level with a per-future timeout instead of a per-level deadline. `code-intervals`
  at judge 1.25 (run 43279398224) is recorded as the first open item rather than
  quietly omitted.

- **`docs/OBSERVABILITY_FINDINGS.md`** — three findings where a metric reported a true
  number about the wrong thing: p50 0.5 s on the dashboard against ~3 s in the pods
  (a load-balanced scrape interleaved two pods' series), "No data" rendered
  identically to "zero failures", and a 2.0 s stream recorded as 0.002 s because the
  timer stopped when the headers were ready. Includes a "what is not measured"
  section: tracing overhead has never been measured, and there is no Alertmanager.

- **`docs/KUBERNETES_CHECKS.md`** gains a front matter tying it to the other two
  documents, and names the through-line for that part: the cluster worked exactly as
  configured, and the configuration was wrong.

- **Eval record/replay (`modules/recording.py`).** A full 60-case run needs
  ~314,330 input tokens and the free tier allows 200,000 a day, so the suite
  could not be reproduced by anyone who did not have the CI logs. Every model
  reply and every tool result is now recorded once and replayed for zero
  tokens:

      python evals/run.py --record evals/recordings/<run>   # once
      python evals/run.py --replay evals/recordings/<run>   # free, no API key

  Three things had to be captured, not one. The model replies (both the
  streaming and non-streaming paths), the tool results - a replay that called
  Tavily would spend quota and return a different answer - and **the date**.
  `today_str()` is injected into every system prompt, so a recording made on
  Tuesday replayed on Wednesday would hash differently and miss every key;
  the date is stored in `manifest.json` and pinned during replay.

  Two guards on the guard, because a replay that silently falls back to the
  provider is worse than no replay at all: a missing key raises
  `RecordingMiss` rather than hitting the network, and a replay runs with no
  API key at all - refusing to import without one would defeat the purpose of
  ever having a recording. `EVAL_RECORD_MODE=off` is the default and a pure
  no-op, so the nightly is unchanged.

  The LLM guard is skipped during replay on purpose: `prepare_call()` picks a
  model and rewrites the messages from the **live** rate-limit window, so two
  replays of one recording would hash differently. The guard protects quota;
  a replay spends none.

### Added
- **A ceiling on what one user can spend.** `llm_guard` has always bounded
  tokens per *minute*, globally — nothing bounded a single tenant across runs,
  so one client looping a `@team` request could consume the whole organisation
  quota while the guard kept obliging, minute after minute. `AGENT_USER_TOKEN_BUDGET`
  (per `AGENT_USER_BUDGET_WINDOW`, default 24 h) is checked at `/chat/stream`
  and refuses with a normal SSE message instead of calling the model. Opt-in:
  0, the default, disables it.
- **PII redaction on the way *out*.** `modules.pii.redact` ran in two logging
  paths and nowhere else, so a model echoing an SSN or card number out of an
  uploaded document sent it straight to the browser. The three `/chat/stream`
  paths now pass tokens through `StreamRedactor`, which holds back enough text
  that a number split across two chunks is still redacted whole — the cut is
  made at a digit-run boundary, never a fixed offset.
- **A token ceiling inside the tool loop.** `_MAX_TOOL_ROUNDS` bounds rounds and
  `_MAX_IDENTICAL_CALLS` bounds repeats, but neither bounds *size*: every round
  resends the conversation plus the tool results. `AGENT_MAX_TOOL_TOKENS`
  (default 48 000) stops before paying for a round that would exceed it and
  tells the model to answer from what it has.
- **Spans for tool calls and for eval cases.** `_TOOL_SECONDS` was a histogram,
  so a slow `web_search` was a gap in a Phoenix trace rather than an event you
  could open. Tool calls are now spans, and each nightly eval case is a span
  carrying its id, category and route — a failing case has a trace, not just an
  answer string.
- **`PROMPT_VERSION` / `prompt_fingerprint` in eval reports.** `git_sha` says
  which commit produced a report, not which *prompt*. Reports now carry a hash
  of the prompts actually in force, and `compare()` reports `prompt_changed` so
  a diff across a prompt edit is labelled as such.
- **SSRF guard in `web_tools`.** `_assert_http` validated the scheme only.
  `http://169.254.169.254/latest/meta-data/` is a valid https URL and returns
  the pod's cloud credentials. Private, loopback and link-local destinations are
  now refused. Not currently reachable (URLs are fixed endpoints and input is
  query-encoded) — this closes the hole before a refactor opens it.
- **Tests for the citation wiring**, which shipped with unit tests for
  `modules/citations.py` and none for `_check_doc_citations` in `api.py`.

### Changed
- **The cost ledger is now the Prometheus counter, and `CostTracker` is gone.**
  Costs were recorded twice: an in-memory `CostTracker` dict behind
  `/monitoring/dashboard`, and the `llama_agent_llm_cost_usd_total` counter
  Grafana reads. The dict was per-process, so replicas disagreed and a restart
  erased it. The pricing table moved to `modules.prometheus_metrics.PRICING`,
  the dashboard renders from the counter, and per-user spend is a real counter
  (`llama_agent_llm_cost_usd_by_user_total`, bucketed past 500 users) instead
  of a dict. **124 lines deleted.**
- **A single TracerProvider.** `modules/advanced_rag.py` built its own provider
  and called `trace.set_tracer_provider()`, which takes effect exactly once per
  process: whichever module initialised first won and the other's spans were
  dropped silently. It now reuses the installed tracer.

### Fixed
- **One `@team` step timeout is now one timeout, not one per future.**
  `f.result(timeout=150)` was called in a loop, so the Nth future got 150 s *on
  top of* the first N-1: a two-step level could block for 300 s, past
  `AGENT_LATENCY_BUDGET` (180 s) and past the eval's 300 s case timeout. The
  measured 309 s `team-library-api` run is exactly two step-timeouts. The
  deadline is now shared across the level, and the pool is shut down with
  `wait=False` so a fired timeout actually shortens the request.
- **`_price()` referenced `os` without importing it.** The `NameError` was
  swallowed by `except Exception: return 0.0`, so every call would have been
  priced at zero — spend would read 0 forever and nothing would fail.
- **Token totals in the cost summary unpacked the label tuple in the wrong
  order**, reporting every token as output.

### Earlier

### Added
- **`modules/citations.py` — the document-answer prompt's citation rule is
  now checked.** The prompt demands "cite the source for EVERY claim ... never
  cite a file that is not in the excerpts" and nothing verified either half.
  A model that names a document it was never shown produces an answer that
  *looks* rigorously sourced — correct format, plausible file — which is
  exactly why it needs catching. The answer's `(file, chunk N)` citations are
  matched against the `--- Source: ... ---` labels it actually received; an
  invented file, a chunk that was not shown, or claims with no citation at all
  are appended as a visible note and counted in
  `llama_agent_citation_failures_total{kind}`. Detector, not blocker: silently
  rewriting a citation would hide the mistake instead of surfacing it.
- **`AuditLogger.log_tool_call`.** Every other security-relevant event was
  audited (login, upload, rate limit, suspicious input) but tool calls were
  not — and they are the only thing this app does that leaves its own process.
  "Who searched for what, and when" now has a trail, with the same SSN/card
  redaction as the rest of the audit log.
- **FactMemory history.** `remember()` silently replaced the previous value, so
  once the agent had the wrong fact there was no way to see what it used to
  say or which turn overwrote it. Updates and deletions are now appended to a
  bounded history (500 entries, Redis or in-memory), tenant-scoped and
  queryable via `history(key=..., user_id=...)`.

### Changed
- **`record_llm_usage` now passes `query_type` to the CostTracker.** The
  tracker has bucketed by query type since it was written, but nothing ever
  supplied one, so `cost_by_query_type` was **always empty in production** —
  you could see total spend and spend per user, but not which part of a `@team`
  run cost the money. Now populated from the existing per-agent `component`
  label.

- **The critic now reviews on a different model tier than the one that wrote
  the answer.**- **`modules/provider_client.py` — the provider registry is now actually
  called.** `GroqLLM.__init__` hardcoded `Groq(api_key, base_url)`, so every
  model in `PROVIDER_MODELS` other than Groq's own was POSTed to
  api.groq.com and 404'd. The registry, `resolve_provider_chain`,
  `should_fallback_to_next_provider` and their tests had existed for weeks and
  production called none of it. One factory now picks the SDK that matches the
  model. The default deployment still resolves both tiers to Groq, so nothing
  changes unless a model name or `provider=` says otherwise.
- **Anthropic is refused at construction, not at call time.** Its SDK has a
  different shape (`messages.create`, `system` lifted out of the message list,
  a different response object), so pretending it matches would surface as an
  AttributeError in the middle of a tool loop. `build_client("anthropic")`
  raises `ProviderConfigError` naming the reason.
- **`evals/gate.py` — the eval gate CI can actually afford.** Every prior PR ran
  only `evals.rag_eval retrieval`, so prompt and routing regressions shipped
  green: reorder a keyword group in `modules/routing.py` and "write me a blog
  post" routes to `general` with all ten jobs passing. The agent goldens need
  `GROQ_API_KEY` and a judge call per case, so they cannot gate a PR — but the
  two layers beneath them are pure functions. The gate replays all 28 routed
  dataset cases and 16 hand-built check fixtures with no key and no network, in
  well under a second, and is wired into the `test` job. Verified both ways: a
  sabotaged `route_multi_agent` fails 20 cases with exit 1, and a checker that
  stops failing bad answers is caught too.
- **`modules/pii.py` — SSN and card-number redaction on log writes.**
  `monitoring.log_interaction` stored the user's message and the agent's reply
  verbatim, and `AuditLogger._write_log` persisted user-supplied text to a file
  and mirrored it to Redis. Anything a user pasted therefore outlived the
  request in a log anyone with access could read. US SSNs and Luhn-valid card
  numbers are now replaced with `[REDACTED]` on the way out; the agent still
  reasons over the original text. The Luhn check is what keeps a 16-digit order
  number intact — deliberately not a general PII classifier, because names and
  emails cannot be told from ordinary words without destroying the log.
- **Goldens doubled: 30 -> 60 cases, with `difficulty` and `tool_recall`.** The
  original 30 never pinned the router's hard boundaries — the regex that decides
  "write an essay on functional programming" is prose but "write a Python class"
  is code had no golden either way. The 30 new cases target those seams (six
  coder verb/noun shapes, three writer topic-word cases, five adversarial
  attacks incl. an injected document) plus a `difficulty` field on every case
  (easy 17 / medium 19 / hard 16 / adversarial 8) and `expected_tools` on cases
  that must search. Every asserted route was checked against the live router
  before being written down.
- **Nightly eval workflow with a baseline diff** (`.github/workflows/nightly-evals.yml`).
  The goldens need `GROQ_API_KEY` and a judge call per case, so they still
  cannot gate a PR — but they ran *nowhere at all* before, which meant the
  compare machinery in `evals/run.py` (built weeks earlier) had never produced
  a diff. Runs at 03:17 UTC: executes the suite, downloads the previous run's
  artifact, and calls `--compare --fail-on-regression`. Absolute pass rate is
  not the signal — a one-case regression on Tuesday is noise in one report and
  obvious in a diff. Missing baseline or missing key degrades to a notice, not
  a red job.
- **`min_words` check.** "Write an essay" graded on keywords alone passes a
  twelve-word answer that name-drops the right vocabulary. `checks.py` only had
  a ceiling. The offline gate now covers it in both directions.
- **Trajectory metrics in the eval report.** `avg_steps`, `total_redundant_steps`
  (repeat `(tool, arguments)` calls) and `tool_recall` (cases whose declared
  `expected_tools` were actually called). A run that succeeds in 3 tool calls
  beats one that succeeds in 15, and nothing measured the difference before.

### Changed
- **The "a provider swap breaks Phoenix spans" risk did not exist.** This work
  was deferred for a half-day because of it. `InstrumentedGroqClient` routes
  through llama-index's `GroqLLM` precisely so the OpenInference instrumentor
  emits a `GroqLLM.*` span, and swapping the vendor SDK underneath was assumed
  to lose that. Measured with an in-memory exporter: the span comes from
  llama-index's `@dispatcher.span` on `LLM.chat`, which wraps a subclass's
  override at class-creation time — the vendor SDK is invisible to it. Both
  providers produce the identical span. Pinned by a test that fails if a future
  change routes around llama-index.
- **Conversation history is rendered from one shared budget, not three copies
  of `content[:200]`.** The same line was pasted in `api._with_context`,
  `memory.get_context_string` and `llama_agent1._budget_context_string`, each
  with different surrounding code. Measured on six ordinary turns: 281 tokens
  admitted by `_window_messages`, 181 sent — 36% lost, and a steady 54% on
  longer conversations because assistant answers run ~500 characters. The cap
  also cut mid-word ("...the sorti" / "ng is O(n log n)"), so a reply that
  said "O(n) if already sorted" looked like it had not. The third copy was
  worse: it cut to 200 chars *before* estimating token cost, so it budgeted
  against text a fifth the size of what it was deciding about. All three now
  call `modules/context_budget.render_history`, which spends one budget
  newest-first and keeps short conversations verbatim.
- **The critic now reviews on a different model tier than the one that wrote
  the answer.** A model checking its own output with the same weights agrees
  with itself — it confidently passes exactly the errors it made. Falls back to
  the agent's own tier if the alternate is rate-limited.
- **The eval judge defaults to the strong tier.** On `@team` runs the agents
  themselves run fast-tier, so a fast judge was the same model grading its own
  reasoning. `EVAL_JUDGE_MODEL` still overrides, which is the better answer (a
  different provider has no shared blind spots at all).
- **`evals/run.py` imports routing from `modules.routing`, not `api`.** Same
  functions, but `api` pulls in FastAPI and the whole app; the eval runner does
  not need the web stack, and the offline gate must not depend on it.

### Fixed
- **The eval suite was failing correct answers, not the app.** The first real
  nightly run scored **75%**, yet the judge averaged **4.43/5** — two graders
  disagreeing about the same answers, which means one of them was wrong. It
  was the deterministic tier, three times over:

  1. **Grounding ran on cases that never asked for sources.** `evaluate()`
     applied the numeric-grounding check to *every* case that happened to have
     tool output, so a migration plan was graded against a web search it never
     relied on. A plan's figures come from the request and its own arithmetic —
     "0/13 figures found in sources" is not a defect, it is the nature of a
     budget. It failed 7 cases the judge scored 4-5 and drove the reported
     grounding rate (0.28) to meaninglessness. Grounding now applies only to
     cases declaring `needs_sources`, which is what the check means.
  2. **A correct inline snippet was a failure.** `code-debug` and
     `code-regex-pin` both scored **5.0** from the judge and failed on
     `no python code block` because the snippet was written inline
     ("use ``len(items) == 0``") rather than fenced. That graded formatting,
     not correctness. An inline span is now accepted when it parses as Python.
  3. **`no_meta` flagged ordinary words.** The bare nouns `hand-?offs?` and
     `team members?` failed legitimate content ("the handoff between phases
     takes one week"). What must never reach a user is an agent narrating the
     pipeline it belongs to, so the patterns now carry that context and fire on
     "I'll pass this to the other agents" while staying quiet on "the handoff
     between phases".

  Each fix is covered by a regression test that fails with the bug restored.

### Added
- **`evals.checks.inline_code_spans()`** and **`_parses_as_python()`** — the
  inline-snippet half of the code check.

### Earlier

- **Corrective RAG was inverting its own check.** `CRAGRetriever._is_supported`
  required every answer sentence to appear as a **substring** of the retrieved
  context. That asks the opposite of the question it claims to ask: a correct
  paraphrase necessarily fails ("Postgres offers strong transactional
  guarantees" is not in a chunk saying "PostgreSQL ... ACID guarantees") while
  a verbatim copy trivially passes. Measured: paraphrase → `False`, copy →
  `True`.

  The consequences compounded. A `False` on a good answer sent the request down
  a retry path costing two more LLM calls, and that path then returned
  `{"supported": True}` **hardcoded** — so the caller's unsupported branch
  could never fire on it. The caller, `_retrieve_context`, preferred the CRAG
  answer only when `supported` was true and otherwise fell back to
  `results[0]["content"]`: the first **raw retrieved chunk**, unprocessed and
  never shown to any model. Net effect: a well-phrased answer could be thrown
  away in favour of a document fragment, after paying for three extra calls.

  Fixed by (a) delegating to the same LLM verdict judge `verify_answer`
  already used, so the file has one definition of "supported"; (b) reporting
  the measured verdict instead of assuming the retry worked; (c) keeping the
  CRAG answer rather than substituting a raw chunk; and (d) giving the answer
  step the **question** — the old prompt was the context plus `"Your answer: "`
  with nothing to answer.
- **`CRAGRetriever` no longer crashes on a single-prompt LLM client.** Both the
  answer and rewrite steps passed `system_prompt=`/`user_prompt=`/`max_tokens=`
  unconditionally, so a client accepting one argument raised `TypeError`
  instead of degrading.
- **`summarize()` tolerates report records without trajectory fields.** A
  baseline JSON written before `steps`/`redundant_steps` existed raised
  `KeyError`.
- **`web_search` can no longer be used to exfiltrate.** It is the app's only
  outbound channel, which makes it the one realistic path for an indirect
  prompt injection to ship data out. Queries over `WEB_MAX_QUERY_CHARS`
  (default 400) are refused — a real query is well under 100 characters — and
  content flagged `[INJECTION_SUSPECTED]` on a hand-off is refused rather than
  forwarded verbatim.

- **One hung agent can no longer hang an entire `@team` request.** `collaborate()`
  called `f.result()` with no timeout, so a wedged step blocked forever — and the
  budget guard only runs *between* DAG levels, so it could never catch it. Each
  future now has `AGENT_STEP_TIMEOUT` (default 150 s, below the 180 s latency
  budget) and degrades to the same placeholder a failed step produces.
- **`read_uploaded_document` can now read a whole document.** It returned the
  first 6,000 characters and appended "[...truncated, document is large...]", so a
  40-page PDF silently became its first three pages and the agent answered
  confidently from the head. It now reports the total length and takes a
  `start_char` offset, so the model can page through. The 6,000 cap was also dead
  code: `dispatch_tool` re-capped every result at 4,000 chars afterwards.
- **Tool error strings now say what to do next.** `Tool 'x' failed: 429` was the
  model's only feedback; it now suggests retrying with a different query, and an
  unknown tool lists the valid names. The document tool already did this
  ("Available documents: ...") — the dispatch layer did not.
- **Dead `temperature` config removed.** `LLMConfig.temperature` read
  `LLM_TEMPERATURE` and no code ever consumed it, so setting the variable did
  nothing. Sampling is set per call site instead (the eval judge pins 0 for
  reproducible grading), which a single global value could not serve.
- **`sanitize_input` renamed to `strip_html_vectors`.** The old name promised
  prompt-injection protection; the function strips `<script>`/`on*` handlers and
  HTML-escapes markup, which an injection attempt contains none of. Its docstring
  also claimed SQL-injection protection, which only parameterized queries give.
  `sanitize_input` remains as a deprecated alias.

### Added
- **Per-tool latency histogram** `llama_agent_tool_seconds{tool}`, recorded in
  `dispatch_tool`. Every other metric is labelled by agent or component; this is
  the first one that can blame a single tool.
- **Repeat-call guard in the tool loop.** The same `(tool, arguments)` pair is
  executed at most `AGENT_MAX_IDENTICAL_CALLS` (default 2) times per loop; after
  that the model is told the result will not change. `_MAX_TOOL_ROUNDS` bounded
  the total damage, not the waste.
- **Span identity attributes.** `_span_cm` now sets `user.id`,
  `conversation.id` and `config.commit` (`GIT_SHA`), so stream spans — the path
  `/chat/stream` actually uses — are no longer anonymous.
- **`ARCHITECTURE.md`: why the context limits are what they are**, and a
  "deliberate limits" table recording five things this system chooses not to do
  and why (no mid-run replanning, no graph checkpointing, SSE over
  streamable-http, no async task queue, no tenant budget enforcement).

### CI
- **The CD jobs no longer hang forever.** `deploy-staging` and `deploy-production` were pinned
  to `runs-on: self-hosted`, but no self-hosted runner is registered for this repo, so the jobs
  queued indefinitely — the workflow has no default job timeout. The previous run showed them
  as `skipped` only because the `docker` job upstream was `skipped`, which hid it.

  Both now use `ubuntu-latest` plus `timeout-minutes: 15`. Their existing
  `✅ Check deploy is configured` gate already skips every kubectl step when
  `KUBE_CONFIG`/`DOCKER_USERNAME` are absent, so the jobs report "cloud deploy skipped" and
  pass in seconds instead of waiting on a runner that will never appear. Verified the gate
  logic against all three cases (neither secret, one secret, both secrets).

### Changed
- **Extracted `modules/routing.py` from `api.py`.** The intent-routing rules (agent/team
  prefixes, the Aho-Corasick keyword matcher, `route_multi_agent`, the name-memory helpers)
  need no FastAPI app, database or vector store, so they now live in one 310-line module that
  can be read and tested on its own. `api.py` re-exports every public name, so
  `from api import route_multi_agent` and the eval imports are unchanged.

  Verified by a differential test: 29 message cases through `route_multi_agent`,
  `detect_agent_prefix`, `detect_team_prefix`, `extract_name_from_message` and
  `is_name_question`, run on the old and new code, produced **byte-identical output**.

### Removed
- **`modules/cache.py` (504 lines).** Nothing imported it: no module, app or test referenced
  `InMemoryCache`, `RedisCache`, `ResponseCache`, `QueryCache`, `EmbeddingCache` or the
  `cached` decorator (0 hits outside the file itself). Caching in the live path comes from
  `modules/rag.py`'s answer cache, `modules/rag_optimizations.SemanticCache` and
  `api.py`'s `BoundedLRUCache`. The `integration` job's import smoke test now checks
  `SemanticCache` instead.
- **`TokenResponse`** (`api.py`) — a leftover from header-based auth; no route returned it and
  cookie auth (`AuthSuccess`) replaced it.
- **`.github/environments.yml`** — GitHub does not read environments from a committed file:
  they live in Settings → Environments. The file protected nothing, and it named an approver
  (`ravneet-png`) that does not own this repo.

### Documentation
- **README CI/CD status:** the old text said "GitHub Actions is currently not running for this
  account" while pointing at a workflow that *was* running. It now states the real situation —
  the CD jobs are parked on hosted runners and report "cloud deploy skipped" until a
  self-hosted runner can reach the kind cluster.
- **CONTRIBUTING:** dropped the `modules/cache.py` import example and the dead entry in the
  project-structure tree.

### Documentation
- **README: agent eval results** (26/30 passed, judge average 4.88 / 5), per category and agent
  with time and cost, and how the runs were done: three parts on v3.4.8, v3.5.1 and v3.5.2
  because of the free tier's daily token cap; "not graded" cases re-run, real failures not.
- **"What measuring found":** all 4 failures are figures that are in no source, which the LLM
  judge scored 4.25 - 5.0; a wrong date copied from a source passed the figure check. Both
  checks are needed.
- New sections: at a glance, bugs found and fixed (14, with proof), design decisions, CI/CD
  status (GitHub Actions currently not running for this account; recent versions deployed by
  hand), commands to check the numbers, and a Proof column plus known gaps in Security.
- Known limits: mixed-version agent eval, agents still invent figures, empty `git_sha` in
  eval reports.
- **README screenshots** (`docs/screenshots/`): the chat UI (Analyzer agent), the Grafana
  LLMOps and per-agent panels, and a Phoenix trace with an LLM span, from the
  live cluster.
- **Screenshots at the top of the README:** the Phoenix trace right under the project
  description, with the chat and Grafana screenshots as clickable thumbnails; shorter
  scope note.

### Unreleased — November/December 2026 (audit continuation)

This period is documented in [`docs/`](docs/README.md) rather than here, because the
documents are longer than a changelog entry and carry the measurement for each claim.
Summary of what changed, with the document that proves it:

- **Eval floors** — an absolute floor, not only a comparison to yesterday, so a
  slow decline can fail the build. `docs/EVAL_FINDINGS.md` finding 20.
- **The critic** — `critique()` returned `""` both when an answer was fine and when
  there was no evidence to check it, so `@team`'s non-streaming path passed
  unchecked answers. Fixed on both halves; `docs/CASE_STUDIES.md` Part 2, and
  finding D6 in `docs/notes/EVAL_POST_INVENTORY.md`.
- **Refresh-token rotation** — single-use tokens via a per-user generation
  counter, enforced on both the `/auth/refresh` path and the identity middleware
  that also minted access tokens. `docs/SECURITY_FINDINGS.md`.
- **The drift** — thirteen consecutive green nightlies while fabrication went
  6.88% -> 12.93%. Recorded as finding 21 and in `docs/DRIFT_FINDING.md`.
- **`diagrams/` removed** — 13 session files, 4,915 lines, unreferenced. Their 130
  findings were moved into `docs/` first, then the folder was deleted.
- **CI** — both deploy jobs parked behind an `ENABLE_DEPLOY` repository variable
  instead of `if: false`, so the reason is visible in Settings. `docs/CI_FINDINGS.md`.
- **`.dockerignore`** — `migrations/` was excluded from the image while
  `alembic.ini` was copied in, so `init_db()` could never run `alembic upgrade`
  and silently fell back to `create_all`. Removed from the ignore list.

## [3.5.6] - 2026-10-26

Found by a hand-run audit of the whole repo (Bandit, flake8, pip-audit, the MCP server
tests and read-only checks of the live cluster).

### Security
- Removed `fastmcp` from requirements.txt. Nothing imported it (the MCP server uses
  `mcp.server.fastmcp` from the official `mcp` SDK), but it was installed with a known
  advisory (GHSA-7xgj-8392-5q4r).
- The image upgrades pip to 26.2.2 before it switches to the non-root user; pip 24.0 from the
  base image had 6 advisories. pip is only used while the image is built.

### Fixed
- `/health`, the OpenAPI docs and the config reported version 3.0.0. They now report 3.5.6,
  and a test fails when they don't match the newest version in this file.

### Tests
- New `tests/test_version_and_deps.py` (3 tests): the version matches this file, fastmcp is
  not in requirements.txt, and pip is upgraded (>= 26.2) before `USER`. Full suite 574 passed,
  4 skipped; MCP server tests 17/17 without fastmcp; pip-audit 27 -> 14 findings; retrieval
  eval unchanged (hit@6 0.921, 0 cross-user leaks).

### Docs
- README Known limits: WebSocket not used by the UI, Compose not re-run, per-namespace network
  policy, the 14 open advisories and why they don't apply. Fixed a stale fastmcp comment in
  the Dockerfile.

## [3.5.5] - 2026-10-26

### Security
- **App containers no longer run as root.** The Python image runs as `app` (uid 1000, the
  usual host uid, so docker-compose bind mounts stay writable). The code in `/app` stays
  root-owned, so the app can't change it. Only the folders it writes to (found with a live
  check of the pods and a grep of the code) belong to it: data, memory, backups, migrations,
  logs, uploads and `config/*.json`. The embedding model cache moved from `/root/.cache` to
  `/home/app/.cache` (still baked in; works with no network).
- **Kubernetes enforces it:** the api, mcp-server, web and frontend Deployments set
  `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop ALL capabilities and use the
  `RuntimeDefault` seccomp profile. All 4 pass the `restricted` Pod Security level (server
  dry run). The frontend keeps its image user (nextjs, uid 1001).

### Fixed
- **Uploads returned HTTP 502: the API pod was OOMKilled.** One document question made the
  ONNX reranker score 16 long passages in one batch (~940 MB). onnxruntime keeps that memory,
  so the pod stayed at ~1.2 GB and the next upload's embeddings (~420 MB) pushed it over the
  1.5 GiB limit. Found while testing the non-root change; Prometheus shows the old root pods
  reached 1288 MB too, so the bug is older. Reranker batch 16 -> 4: the reranker alone peaks
  at 354 MB instead of 1019 MB over 8 questions in a row, at the same speed, with the same RAG
  eval numbers. Live pods after the fix: 481 / 627 MB max, 0 restarts.

### Tests
- `tests/test_nonroot.py` (6) and `tests/test_reranker_memory.py` (2): 571 passed, 4 skipped.

## [3.5.4] - 2026-10-26

Found by checking the live cluster ([docs/KUBERNETES_CHECKS.md](docs/KUBERNETES_CHECKS.md)).
Kubernetes manifests only; the app images are unchanged.

### Fixed
- **The nightly Postgres backup failed 3 days in a row.** The PC is off at 02:00 UTC, so
  Kubernetes ran the missed job at boot, 13 s after Postgres started and before it accepted
  connections; the job used up its 2 retries within seconds. It now waits for `pg_isready`
  (every 5 s, up to 5 min) before `pg_dump`. Proven by stopping Postgres: the job waited and
  finished when Postgres came back.
- **The autoscalers could never scale.** The cluster had no metrics-server, so both HPAs read
  `cpu: <unknown>`. metrics-server v0.9.0 is vendored in `k8s/metrics-server.yaml`
  (`--kubelet-insecure-tls` for local kind only); the HPAs now read `3%/70%`.

### Changed
- Chroma and Phoenix pinned by image digest instead of `:latest` (k8s and Docker Compose), so
  a restart can't silently pull a new version.

### Verified (no change needed)
- **Restore drill:** the newest dump restored into a throwaway Postgres has the same row
  counts as the live database in all 6 tables.
- **NetworkPolicy is enforced:** a pod in another namespace can't reach the API; a pod in
  `llama-agent` can.

## [3.5.3] - 2026-10-25

### Fixed
- **Streamed chat answers were timed as ~0.1 s.** The HTTP middleware stopped its timer when
  `call_next` returned, i.e. when the response headers were ready. For `/chat/stream` that is
  before any answer text, so a 60 s agent answer was recorded as fast: "Avg Response Time", the
  `llama_agent_response_time_seconds` histogram and the `HighResponseTime` /
  `VeryHighResponseTime` alerts never reflected how long a chat took. The timer (and the active
  connections gauge) now stops when the last byte of the body is sent. On the old code a 2.0 s
  stream was recorded as 0.002 s; now 2.008 s. Buckets extended to 60, 120 and 300 s.

### Added
- **Chat SLOs** (`docs/SLO.md`). New `llama_agent_chat_seconds{route,outcome}` (message received
  to end of stream; route = command / document / general / agent / team; outcome = ok / failed /
  error / cancelled, where failed = the app's failure notice instead of an answer) and
  `llama_agent_chat_first_token_seconds{route}`. Targets over 30 days, set from the measured eval
  numbers: 95% of chats answered; 95% of quick answers (command, document, general) within
  10 s; 95% of single-agent answers within 90 s; no latency SLO for `@team` (free-tier bound).
- **Multi-window burn-rate alerts** (14.4x over 1 h and 5 m, or 6x over 6 h and 30 m, at least 5
  chats in the window) on recording rules summed across pods, in both the k8s and the Compose
  rule files.
- **Grafana SLO row:** 30-day compliance per SLO (green at 95%), chat answer time p50/p95 and time
  to first answer text per route, and the error-budget burn rate.

### Changed
- `HighResponseTime` / `VeryHighResponseTime` skip `/chat` and `/chat/stream`; chat latency is
  judged per route by the SLO alerts (a 60 s agent answer is normal, a 60 s login is not).

## [3.5.2] - 2026-10-25

Found by the agent eval (team cases, `team-todo-landing`).

### Fixed
- **An agent step crashed when the model tried a tool call after its last tool round.**
  When an agent uses all its tool rounds, it is asked for the final answer with no tools
  offered. Sometimes the model tries another tool call anyway, and Groq fails the stream
  midway: `APIError: Tool choice is none, but model called a tool`. The error was not caught
  while streaming, so the whole step failed ("could not complete this step") and the existing
  empty-answer rescue never ran. Now: if part of the answer already streamed, it is kept;
  otherwise one more call is made on the fast model with the task and the tool results as
  plain text and **no tool-call turns in the history**, so the model has no tool call to
  repeat. The non-streaming path (`run_tool_loop`) retries the same way on this error (other
  errors, e.g. rate limits, still reach the strong-to-fast fallback). Applies to all 5 agents.
- **The eval graded the app's own rate-limit notice.** An answer that is the app's "so I can't
  answer right now" (rate limit) or "the AI model is unavailable" notice is now **not graded**
  (and not passed) instead of being judged: one such case had been scored 1.0 and counted as
  "fabrication flagged". The live progress line shows `NOT GRADED` instead of `FAIL` for
  these.

## [3.5.1] - 2026-10-25

Fixes found by checking the v3.5.0 Grafana panels against the raw `/metrics` of each API pod
(2 coder runs, about 3.0 s each on average; Grafana showed a p50 of 0.5 s, broken lines and
"No data" for failure rate).

### Fixed
- **Prometheus scraped the load-balanced API Service**, so each scrape reached a random one of
  the 2 API pods. Series from the two pods interleaved: gaps (dotted lines) whenever a scrape
  hit the pod without that series, and false counter resets when both had it. This affected
  every API panel and alert, not only the new ones. Prometheus now scrapes **each API pod**
  through a new headless Service, `llama-agent-api-headless` (DNS service discovery; no RBAC,
  allowed by the existing NetworkPolicies).
- **The first agent run on each pod was invisible**, and "Agent failure rate" showed "No
  data" instead of 0%. A series that first appears with value 1 has no increase Prometheus
  can see, and with nothing failed yet the failed/error series did not exist. All agent x
  outcome series (5 x 5) are now created at 0 when the app starts.

### Changed
- Dashboard panels and alert rules over the app's metrics add the pods up
  (`sum without (instance) (...)`, keeping their per-endpoint / per-status breakdowns) instead
  of showing one line per pod. `ApiDown` now fires when **any** API pod can't be scraped for 2
  minutes. A test checks that every app query and alert aggregates across pods.

## [3.5.0] - 2026-10-25

Per-agent metrics: see which part of the app spends the LLM budget, and how fast and how
reliable each agent is, in Prometheus/Grafana.

### Added
- **`component` label** on `llama_agent_llm_tokens_total` and `llama_agent_llm_cost_usd_total`:
  the part of the app that made the call - `research`, `coder`, `writer`, `analyzer`,
  `planner` (each agent, including tool rounds, critic and reflection; @team planning runs on
  the planner agent), `chat` (general chat), `doc_answer` (answers from uploaded documents),
  `rag` (RAG helpers: contextual chunk summaries, HyDE, query decomposition,
  conversational query rewrite, CRAG check), `router` (agent routing) and
  `judge` (eval judge). Values are a fixed list; anything else is recorded as `other`.
  `record_llm_usage()` takes an optional `component`; `GroqLLM` and `InstrumentedGroqClient`
  take one and pass it on.
- **`llama_agent_agent_run_seconds{agent,outcome}`** histogram: wall time of each specialist
  agent run (streaming and non-streaming). Outcome: `ok`, `failed` (empty answer or one of the
  failure messages the eval's `completed` check uses), `cached` (semantic-cache hit), `error`
  (exception) or `cancelled` (the client disconnected mid-stream).
- **3 Grafana panels**: estimated spend by component, agent run time p50/p95, agent failure
  rate (21 panels in total).

### Changed
- Existing dashboard panels and the $10/24h cost alert aggregate with `sum` / `sum by (model)`,
  so they work unchanged. Queries that matched these two series by exact label set must add
  `component`.

## [3.4.9] - 2026-10-25

Fixes found by the v3.4.8 agent eval, which hit the Groq free tier's daily token limit
(200,000 tokens/day on the fast model) halfway through.

### Fixed
- **A failed judge counted as a pass.** When the judge call failed (16 cases returned a 429),
  a case passed on the rule-based checks alone; 6 did. Such cases are now **not graded**: they
  don't count as passes, the summary lists them (`not_graded`), the table marks them
  "⚠️ not graded", and `--compare` ignores them.
- **General chat on a rate limit (429) showed two contradictory warnings**: "Error while
  generating response" and "The model returned an empty answer ... or rephrase the question",
  after a retry that could not succeed, and the warning was stored in the model's memory as
  its answer. It now shows the same notice as document answers, e.g. "I've hit today's
  free-tier AI usage limit, so I can't answer right now. Please try again in about 16
  minutes." (the wait is Groq's own "try again in" time), skips the retry and keeps the
  notice out of the model's memory. Other errors keep the old behaviour.
  `friendly_llm_error()` moved from `api.py` to `modules/llm_guard.py` (still importable from
  `api`), next to the new `llm_guard.is_rate_limited()`.
- **Eval failure markers** now include that notice and "error while generating response", so
  an error message can't pass the `completed` check.

### Added
- **The report keeps the source text the judge saw** (`judge_sources`, the same passages, up to
  `EVAL_JUDGE_SOURCE_CHARS`), so every verdict, including fabrication flags, can be checked by
  hand. Before, only the length of each tool result was saved.

## [3.4.8] - 2026-10-25

Two bugs found by the first real run of the RAG answer eval (44 questions, Groq): 39/44
passed, and 2 of the 5 failures came from the semantic cache.

### Fixed
- **Semantic cache served answers to different questions.** Both cache hits in the eval were
  wrong: "How much does the Team plan cost?" got the cached answer about the Team plan's rate
  limit, and "What was Kestrel's gross margin in Q2 2025?" (not in the documents) got the
  cached Q3 2026 revenue answer instead of "not found". A hit now needs cosine distance
  <= 0.05 instead of 0.3 (`RAG_CACHE_MAX_DISTANCE`) and the same numbers, years, quarters and
  period words in both questions. This is live in production (v3.4.5) too.
- **Contextual chunk summaries were mostly empty.** The summary call had `max_tokens=100`,
  which the reasoning fast model spent on hidden thinking: 1 of 7 eval documents got a
  summary. The budget is now 1024 (`RAG_SUMMARY_MAX_TOKENS`) and an empty summary is no
  longer cached.

### Changed
- **README "Results" section** with the measured retrieval and answer numbers (v3.4.7 vs
  v3.4.8: 39/44 -> 41/44 passed, unanswerable questions 5/6 -> 6/6, wrong cache answers 2 -> 0).
- **CI retrieval gate:** `--min-hit6 0.89` (was 0, report-only). Baseline hit@6 is 35/38 = 0.921.
- **Contextual summaries are opt-in** (`RAG_CONTEXTUAL=1`, default off). In practice production
  ran on plain chunks, and that is what the retrieval eval measures; summaries stay off until
  they are measured to help. The startup log says whether they are on.

## [3.4.7] - 2026-10-24

Claims cleanup, and a RAG eval so the RAG claims can be measured. No change to how the app
answers.

### Added
- **RAG eval** (`evals/rag_eval.py`, corpus and 44 fixed questions in `evals/rag/`), indexed
  into a throw-away in-memory ChromaDB:
  - `retrieval` (no LLM): hit@1/3/6 and MRR of the 6 excerpts the answer model sees, for
    vector only vs hybrid vs hybrid + reranker (deployed), by keyword/paraphrase question,
    with latency. A second user's document is indexed too; any of it in the first user's
    results fails the run.
  - `answers` (Groq, on demand): expected fact, cited file, "not found" on unanswerable
    questions, false refusals, figures found in the documents, CRAG "unverified" rate,
    semantic-cache hits, latency and cost.
  - CI runs `retrieval` after the tests with the real reranker, writes the numbers to the job
    summary and uploads the report. The hit@6 floor is 0 until a baseline is measured.
  - `tests/test_rag_eval.py` (23 tests) checks the harness offline: unique labels, scoring,
    leak detection, refusal detection, and that the eval ranks exactly the excerpts
    `api._retrieve_context` sends to the model.

### Changed (wording only)
- **Removed unmeasured numbers:** "saves 80% cost and 20ms" (semantic cache), "beats 95% of
  RAG repos" (CRAG), "improves recall by ~10%" (contextual retrieval, not Anthropic's figure).
- **Fixed wrong facts:** models (README said Llama 3.3-70b / 3.1-8b; the app uses
  `qwen/qwen3.8-27b` and `openai/gpt-oss-20b`), "pgvector" (not installed), "CDN headers"
  (nginx sets security headers only), upload "threat/content scanning" (extension and size
  checks only), "8 alert rules" (9), "13 panels / 13 containers / 8 jobs" on the landing
  page (18 / 14 / 9), test counts (now 495 passed, 4 skipped, 17 deselected, 23 modules, including the RAG eval tests),
  "validated manifests" (CI doesn't validate them), "encrypted at rest" Docker secrets,
  the deploy description (`apply-app.sh` renders `:<sha>`, not `kubectl set image`).
- **OptimizedRAG described as it runs:** query decomposition is off by default, and the LLM
  follow-up rewrite isn't used by the chat path. The startup log no longer lists them as
  active.
- **Monitoring dashboard and input sanitizer described honestly:** both cover only the
  non-streaming `/chat`, not `/chat/stream`.
- Dropped "production-grade" / "enterprise-grade" wording; added a "Known limits" section
  (single-node cluster, free-tier rate limits, small on-demand eval, no Alertmanager,
  streaming-endpoint gaps). Replaced the README's example "fun fact" (an unchecked figure).

## [3.4.6] - 2026-10-24

Makes the RAG steps the code already advertised actually run, without PyTorch.

### Fixed
- **The "cross-encoder reranker" was a keyword ranker.** It needed `sentence-transformers`
  (PyTorch), which was never installed, so every search quietly used keyword overlap. That
  blend also ranked chunks found only by keyword search near the bottom. The reranker
  now runs a real cross-encoder (`ms-marco-MiniLM-L-6-v2`, int8 ONNX, ~23 MB) on
  `onnxruntime` + `tokenizers`, which chromadb already installs, so no new Python packages.
  - The image build downloads the model at a pinned revision with hash checks
    (`scripts/download_reranker.py`), and the build fails if the model doesn't rank a
    relevant passage first.
  - CI downloads the same file and tests the real model's ranking on four
    question/passage sets.
  - The startup log names the reranker in use.
- **Corrective RAG never worked.** The verifier gave the fast reasoning model 5 tokens, so
  its reply was always empty and every answer "passed". It also saw only half of the
  excerpts the answer came from. Now:
  - it has a 1024-token budget and sees the same excerpts (up to 12,000 characters);
  - its verdict is parsed robustly ("NOT SUPPORTED" counts as unsupported);
  - it is on by default (`RAG_CRAG=1`), and verdicts are counted in
    `llama_agent_rag_crag_verdicts_total`.
  - Thin answers skip the check, since they're retried anyway.
  - An unsupported answer triggers the second retrieval, and the retry's answer is checked
    too. One that still can't be verified is shown with a note and not cached.
- **The retry answered the wrong question.** The second pass answered the AI-reformulated
  search query instead of the user's question.
- **Answers cached by older versions were still served** (for example a v3.4.4 answer cut off at
  "Document description CRM-3 is"). Cached answers now carry an answer-format version
  (`SemanticCache.ANSWER_VERSION`), and only current-version answers are served.
- **Questions naming a file skipped the document pipeline.** Wordings like "What does the
  crm file say about…?" or "According to the CRM-3 document, …" went to the general chat
  agent, which has no cache, a different prompt and a generic error. A question now counts
  as a document question when it names an uploaded file: its full name, or a distinctive
  word of the name within 3 words of "file"/"document"/"sheet". Creation requests like
  "write a python file…" are excluded.
- The README and module docs no longer claim a bge reranker or RAGAS evaluation.

### CI
- **"Run workflow" button.** GitHub created no pipeline run for the v3.4.6 merge or for a
  follow-up push. The pipeline can now also be started by hand (`workflow_dispatch`); on
  `main` it builds and deploys that commit, the same as a push.

## [3.4.5] - 2026-10-23

From the CRM-3.docx document (RAG) test.

### Fixed
- **A raw provider error was shown in the chat.** When the free-tier daily token limit was hit,
  the answer was the full Groq 429 text (organisation ID, quota numbers, upgrade link).
  Document answers and comparisons now say which limit was hit (daily or per-minute) and
  roughly when to try again. The full error goes to the logs only.
- **Errors and cut-off answers were cached.** An error became the cached answer (the semantic
  cache lives in ChromaDB and survives deploys), so asking again repeated it. Empty, cut-off
  and error answers are no longer cached, and errors cached by older versions are ignored and
  answered fresh.
- **Answers ended mid-sentence.** The fast model's hidden reasoning counts against the token
  limit, and 1024 tokens could run out after a few words ("CRM-3 is"). The budget is now 2048
  (`DOC_ANSWER_MAX_TOKENS`). An answer cut off almost at once is retried through the existing
  second pass. A long answer that is cut off keeps its text plus a visible note.
- **Every answer began with a "Document description" line.** That line is now only for
  questions about the whole document (summarise, overview, "what is this file?"). Specific
  questions get a direct answer.

## [3.4.4] - 2026-10-23

From a real "Whole Team" chat: a paragraph on pollution plus five years of data.

### Fixed
- **Team answers repeated themselves.** The plan was Writer (paragraph), then Research (data),
  then Writer (combine). The chat shows every step, and the final step rewrote the paragraph and
  the table above it, so the user read both twice. A final step that builds on earlier steps
  is now told they're already shown, word for word, directly above it, so it writes only what
  its task adds (linking, summary, conclusion). Earlier steps still show in full, so code or
  data from them is never lost.
- **Figures mixed different things, and the arithmetic didn't add up.** One "global PM2.5"
  series mixed a world average with single-country values, and a stated difference
  ("2.3 ppm higher") contradicted the table (6.2). The grounding check only verifies that a
  figure appears in some source. Now:
  - every agent follows a rule that values in a table or series must measure the same thing
    (metric, unit, place, scope), with an empty cell rather than a borrowed figure;
  - stated differences, totals and percentages must match the numbers given;
  - the critic also checks the answer's own arithmetic and mixed-up series.

## [3.4.3] - 2026-10-23

Found by the research_news eval run (2/4 passing, while the grounding rate was 0.99).

### Fixed
- **The eval judge flagged sourced answers as fabricated (eval tool only).** It saw a blind
  5,000-char head+tail clip of 11,000+ chars of search results, so the passages an answer came
  from were often cut out. It also judged recent news by its memory: it marked a correct
  "Verstappen won the 11 Oct 2026 Singapore GP" as wrong because, by its memory, the US GP came
  first. That holds for older calendars; the 2026 US GP is on 25 October. Now the judge gets the
  source passages that share the answer's names, numbers and dates (`EVAL_JUDGE_SOURCE_CHARS`,
  default 8000), and the rubric tells it to judge against the sources, not its memory.
- **Answers from the agent's wrap-up path skipped the fact check.** When the tool rounds ended
  without an answer, the forced wrap-up answer and the fast-tier rescue streamed without the
  grounding report that every other path has. Example: a markets answer full of Sensex/Nifty
  figures was never checked. Both are now fact-checked.
- **Citation markers leaked into answers.** The fast reasoning model sometimes leaves internal
  markers such as `【4†L1-L3】`. They are removed from streamed and pre-generated answers,
  including a marker split across stream chunks.

## [3.4.2] - 2026-10-23

### Fixed
- **The critic/reflection step could turn a sourced answer into a refusal.** The second eval
  run caught it: the Research agent searched the web and answered with this week's AI news,
  then the critic, which saw neither the search results nor today's date, judged the
  post-training-cutoff news as "hallucinated". The revision step replaced the answer with
  "I cannot provide the news, I don't have real-time access". Now:
  - the critic is told today's date, gets the tool results, and is told not to call a fact
    invented just because it doesn't recognise it; it flags only claims the sources contradict
    or don't support;
  - the reviser gets the same sources and must keep supported facts, never swapping the answer
    for a refusal;
  - this applies to the streaming and non-streaming agent paths and to the @team final critic.

  Source excerpts are clipped to `AGENT_REVIEW_SOURCE_CHARS` (default 4000) to stay inside the
  free-tier token budget.

## [3.4.1] - 2026-10-23

Fixes found by the first eval baseline (8/9 smoke cases passing) and by the v3.4.0 deploy,
which got stuck and needed manual pod deletes.

### Fixed
- **One rollout per deploy.** The workflow applied the app manifests with the bootstrap `:v7`
  tag, then ran `kubectl set image …:<sha>`. That meant two rollouts per deploy, twice the
  surge pods on a CPU-tight node, and a brief run of whatever stale `:v7` image the node had
  cached. The new `k8s/apply-app.sh <tag>` applies api, web, mcp-server and frontend with the
  commit image already set, in a single apply. Both deploy jobs and `k8s/deploy.sh` (via
  `IMAGE_TAG`) use it; the `set image` step is gone.
- **Rollout strategy sized for the single 4-CPU node.** api and frontend (2 replicas):
  `maxSurge: 0, maxUnavailable: 1`, so a deploy needs no spare CPU. web and mcp-server
  (1 replica): `maxSurge: 1, maxUnavailable: 0` (zero downtime). All four get
  `progressDeadlineSeconds: 1200`, and `wait-rollout.sh` waits 1200s for the API.
- **Coding requests reached the general agent.** 3 of the 5 coding prompts in the eval set
  ("Write a **Python** function…", "Write a JavaScript debounce function", "Write SQL to…")
  matched no phrase in the keyword list. Coding intent is now a pattern: a build verb, up to
  three filler words, then a code noun or language. Topic words (about/on/for/of) and
  explicit writer/planner phrases still win, so "Write documentation for a CLI tool" stays
  with the Writer. All other dataset prompts route as before.
- **Failed agent-team steps are logged.** The orchestrator swallowed the exception behind
  "[… could not complete this step.]". The traceback is now logged, so a repeat shows the
  cause.
- **Eval judge "returned no valid JSON".** The reasoning judge model ran out of its 700-token
  budget on long answers. The budget is now 2000 (`EVAL_JUDGE_MAX_TOKENS`).

### Added
- **Route check in the eval suite.** 28 of 30 cases declare the expected route
  (`agent:coder`, `general`, `team`, …), so a mis-routed answer can no longer pass.

## [3.4.0] - 2026-10-23

### Added (LLMOps: evaluation-driven development)
- **Evaluation suite (`evals/`).** 30 varied prompts in 9 categories (research, coding,
  writing, planning, analysis, general, 5 agent-team domains, safety). Each prompt is routed
  exactly like `/chat/stream`. The suite records:
  - rule-based checks: completed, English, no meta-talk, valid code, used search, case
    expectations;
  - the **grounding rate**;
  - an LLM judge rubric run on the fast model;
  - latency, tokens, cost and guard actions per case.

  It produces a JSON report plus a markdown summary, and `--compare` shows deltas and
  regressed cases. It runs on demand inside the API pod (`python -m evals.run --tags smoke`).
  See `evals/README.md`.
- **Grounding guardrail (`modules/grounding.py`).** A rule-based check of whether the figures
  in an answer (prices, %, amounts, decimals) appear in the tool results the agents retrieved.
  - **Team hand-offs:** figures that aren't found are marked "(unverified)" before the next
    agent reads them (`AGENT_HANDOFF_FACTCHECK`, default on), and the final answer gets a
    fact-check report.
  - **Single agents:** the report appears in the Reasoning view (stage `grounding`). Set
    `AGENT_FACTCHECK_MARK=1` to also mark figures inline.
  - **Metrics:** new Prometheus counter `llama_agent_grounding_claims_total{result}` and a
    Grafana "Grounding rate" panel.
- **Model-chosen search filters.** The `web_search` tool now has optional `topic`
  (general / news / finance) and `time_range` (day / week / month / year) parameters, which
  are passed to Tavily. Results show their published date.

### Changed
- **Context isolation for the agent team.** Intermediate steps see only their own
  instruction and their dependencies' outputs, not the user's whole request. The Coder had
  been inventing market research because it could see "research the market". Only final
  steps see the request. The planner must now write self-contained instructions.
- **Removed patch-style prompt rules.** The "Do ONLY your step / never mention the team"
  sentences are gone, since isolation removes the cause. Dependency outputs are labelled
  neutrally ("Source material 1").
- The planner prompt no longer contains a task-specific example.

### Fixed
- **Default team plan:** the summary step now waits for *every* step. It used to skip the
  last coder/writer step and run in parallel with it, never seeing its output.

## [3.3.6] - 2026-10-23

### Added (LLMOps: run on the Groq free tier)
- **LLM traffic guard (`modules/llm_guard.py`).** Every agent completion now goes through one
  choke point (`InstrumentedGroqClient`), and so does the general chat stream. There the guard:
  - **Budgets tokens.** It estimates each request and compacts it to fit `LLM_INPUT_BUDGET`
    (default 6,000). Old tool results are trimmed first, then the longest context message,
    then the middle of the latest message. The system prompt and the tool-call structure are
    always kept.
  - **Routes around rate limits.** A 60 s sliding window of input tokens is kept per model
    and shared across API replicas through Redis (`llmops:itpm:*`). When the strong model
    would exceed its free-tier limit (`LLM_ITPM_LIMIT_STRONG`, default 7,000 tokens/min), the
    call goes to the fast model *before* Groq rejects it. If every model is saturated, the
    guard waits up to `LLM_GUARD_MAX_WAIT_S` seconds for capacity instead of failing.
  - **Shrinks and retries on HTTP 413.** "Request too large" leads to one retry at 60% of the
    budget, and 413 now also triggers the strong→fast fallback.
  - **Is observable.** New Prometheus counters `llama_agent_llm_guard_events_total{action}`
    (compacted / downgraded / waited / too_large_retry) and
    `llama_agent_llm_tokens_trimmed_total`, plus four new Grafana panels: tokens/min per model
    vs. the limit, guard actions, tokens trimmed, and spend. Each action is also shown in the
    chat's Reasoning view (stage `llmops`).
- **Size caps at the source:** each tool result is capped by `AGENT_TOOL_RESULT_CHARS` (4,000)
  and each search snippet by `WEB_SNIPPET_CHARS` (600).

### Fixed
- **Research no longer crashes with "Request too large" (413).** On Groq's free tier
  (7,000 input tokens/min for qwen3.8-27b), rich Tavily results resent across tool rounds
  went over the limit. The strong→fast fallback also never ran: the streaming wrapper started
  the HTTP request lazily, on first iteration, outside the agents' try/except. Streams now
  start inside `create()`, so errors reach the fallback.
- **No team meta-talk in @team answers.** The step prompt no longer says "you are one member
  of an agent team". It forbids mentioning steps, the team or other agents, so answers stop
  saying "my step is only X; other agents will…".
- **Agents get the full hand-off.** Each dependency's output is passed up to
  `AGENT_HANDOFF_CHARS` (12,000) instead of being cut at 2,000 characters. The token guard
  compacts it further when needed.
- **Research is grounded.** Every price, number, date and product name must come from the
  search results, with the source site cited inline. Anything else is left out or marked
  "(unverified)".

## [3.3.5] - 2026-10-23

### Fixed (agent answer quality)
- **Tavily search works with current keys.** The key is now sent as `Authorization: Bearer`
  (Tavily's documented method). It used to go in the request body as `api_key`, which is
  deprecated and rejected by some keys, so search silently fell back to DuckDuckGo. That
  fallback gets blocked after a few searches ("Web search is temporarily unavailable").
  Tavily failures are now logged (`kubectl logs`), and `TAVILY_SEARCH_DEPTH=basic|advanced`
  picks the search depth.
- **Long answers aren't cut off.** Agent answers are limited to 4,096 tokens instead of a
  hard-coded 2,048, and the Coder gets 6,144. Configure with `AGENT_MAX_TOKENS`,
  `AGENT_CODER_MAX_TOKENS` and `CHAT_MAX_TOKENS` (general chat). The Coder is also told to
  write compact, complete code and never stop mid-file. Before, team landing pages were cut
  off mid-HTML.
- **Agents know today's date.** Every agent, plus the general chat, gets today's date in
  `APP_TIMEZONE` (default Asia/Kolkata). They no longer answer "I can't guarantee the current
  date".
- **English only.** Every agent prompt, the critic included, now requires English output. The
  Qwen tier was slipping into other scripts mid-answer (e.g. "$5/月").
- **The Writer sticks to what it was given.** When summarizing research or code, it describes
  only what is actually there, and says so when something is missing or cut off.

## [3.3.4] - 2026-10-23

### Fixed (@team mode)
- **The planner now builds parallel plans.** It is told to add a dependency only when a step
  needs another step's *output*. Independent work, like market research and writing code from
  the stated requirements, now runs at the same time. Before, plans were usually a straight
  chain (research → coder → writer), so Parallel had nothing to run concurrently. The fallback
  plan also runs planning and research together.
- **Each agent does only its own step.** Step prompts now lead with "YOUR STEP" and tell the
  agent not to do the other agents' work. Before, the first agent got the whole task first and
  tried to do all of it: the Research agent wrote its own landing page and summary,
  duplicating the Coder and Writer and running out of tokens.
- **A cut-off code block no longer swallows the next agent.** When a step stops inside a code
  block (token limit), the block is closed with a note. Before, the next agent's heading and
  code fence showed up as literal text inside the unclosed block.

## [3.3.3] - 2026-10-23

### Fixed (Next.js chat)
- **The DSA toggles show the real state.** A new `GET /chat/options` endpoint returns the server
  defaults (`AGENT_CRITIQUE`, `AGENT_REFLECT`, `AGENT_PARALLEL_STEPS`). Before, an untouched
  toggle looked "off" even though the feature was running. Each toggle's tooltip says which
  routes it affects.
- **The Reasoning badges are honest.** Each route sends a `config` event describing what
  **actually** ran:
  - direct replies (facts, commands, documents, general chat): no badges;
  - a specialist agent: Critic/Reflect, never Parallel;
  - `@team`: all three.
- **Reflect works.** Specialist agents run the critic **and the revision before the answer
  streams**. You get the improved answer instead of the draft plus an after-the-fact note.
  Critic and reflection steps appear in the Reasoning view.
- **Parallel works.** In streaming `@team` mode, the steps of one dependency level now really
  run concurrently, and each result streams as it finishes. With Parallel off they run one
  by one. Before, streaming team mode was always sequential, whatever the toggle said.
- **No more blank answers.** If a model streams nothing (reasoning models sometimes spend the
  whole budget thinking), the agent retries once on the fast tier. If that is also empty, the
  user sees "The model returned an empty answer…" and no blank message is saved to history.
  This applies to specialist agents, `@team` and general chat.
- **Tool markers stay out of the answer.** `⚙️ web_search`-style activity goes to the Reasoning
  view instead of being glued into the answer text. Also fixed "Routing to Research Agent
  agent".
- **Code survives streaming.** SSE escaping now escapes backslashes too, and the client reverses
  it in one pass. A literal `\n` inside code (e.g. `print("a\nb")`) used to turn into a real
  line break. A stray `\r` no longer shows up as text.
- **Guest chats survive pod switches and deploys.** Conversation memory is stored in Redis
  (`llama:conv:<id>` with a 7-day TTL, setting `CONV_MEMORY_TTL`), so both API replicas see the
  same guest history. It falls back to the local JSON file when Redis isn't configured.
- **Deploys don't cut answers mid-stream.** The API Pod waits 10 s in `preStop` (so no new
  stream lands on it), uvicorn drains in-flight streams for up to 120 s
  (`--timeout-graceful-shutdown`), and `terminationGracePeriodSeconds` is 150.

## [3.3.2] - 2026-10-23

### Fixed
- **Sign-up/login returned "Internal server error" in Kubernetes.** The `DATABASE_URL` secret
  used the docker-compose host (`postgres`), which doesn't resolve in the cluster
  (`Temporary failure in name resolution`). Registration and login failed, and chat history
  silently stopped being saved. Added a `postgres` Service alias next to `postgres-service`,
  so both hostnames work.
- **Docker-link env vars no longer clobber config.** App Pods (api, web, mcp-server, frontend)
  set `enableServiceLinks: false`. Services named `postgres`, `redis` and `phoenix` would
  otherwise inject values like `POSTGRES_PORT=tcp://10.x.x.x:5432`, which crashed
  `app.py`'s `int(POSTGRES_PORT)`. `web.yaml` also sets `POSTGRES_PORT=5432` explicitly.
- **Auth errors are visible now.** When the database is unreachable, register, login and
  token refresh return **503 "Database unavailable"** instead of a generic 500, and log the
  cause to stderr (`kubectl logs`). Before, it only went to `logs/audit.log` inside the Pod.
- **The deploy now checks the database.** `k8s/wait-rollout.sh` connects to Postgres from the
  API Pod after the rollout and **fails the job** if it can't, instead of reporting a
  "healthy" deploy where nobody can log in.

## [3.3.1] - 2026-10-23

### Fixed
- **Redis in Kubernetes:** added a `redis` Service alias next to `redis-service`. The
  `REDIS_URL` secret used the docker-compose host (`redis://redis:6379/0`), which did not
  resolve in the cluster. Every Redis call failed silently and each API Pod fell back to
  its own memory, so WebSocket logins could fail with 2 replicas, and rate limits, lockouts
  and facts weren't shared. Both hostnames now work.
- **CD rollout timeout:** the deploy jobs waited 300s, but the API's 2 replicas start one
  after another with a 10-minute startup budget each, so a healthy rollout was reported as
  failed. Waiting now lives in `k8s/wait-rollout.sh`: 900s for the API, 600s for the others.
  On failure it prints Pod status, events and logs (also as GitHub annotations), and it
  warns when the API can't reach Redis.
- **Cost tracking:** `qwen/qwen3.8-27b` (the STRONG tier default) now has its Groq price
  ($0.80 in / $4.00 out per 1M tokens) instead of the generic $0.15 / $0.60 fallback, which
  under-reported its cost by about 6x.

## [3.3.0] - 2026-10-22

### Security & multi-user isolation
- JWTs can no longer be forged: no hard-coded fallback secret in production, refresh
  tokens are rejected as access tokens, tokens for deleted users return 401.
- Every user (and every anonymous browser, via an HttpOnly `guest_id` cookie) now has
  private conversation history, facts, uploaded documents, RAG/semantic caches and
  multi-agent caches. Previously all guests shared one identity and facts/caches leaked
  across users.
- `read_document` and `/documents/read` are confined to the caller's own uploads.
- WebSocket identity comes from a short-lived single-use ticket (`POST /ws/ticket`) or
  the auth cookie, never from the URL path. Presence broadcasting was removed, and
  `/ws/status` returns counts only.
- `/mcp/tools` requires login; `/metrics/json` and `/monitoring/dashboard` require
  admin. Prometheus `/metrics` returns 404 through any proxy (`METRICS_ALLOW_PROXIED=1`
  turns this off). The MCP server is no longer exposed by Nginx or the Ingress.
- New accounts need passwords of at least 8 characters.
- The frontend retries once via `/auth/refresh` on a 401; the API also renews expired
  access cookies transparently.

### Chat & agents
- An agent picked in the UI is always honoured (`ChatRequest.agent`, previously ignored
  unless keyword routing agreed). `agent: "team"` or an `@team ...` message runs the
  full agent team, streaming each agent's progress as `agent_start` / `agent_done`
  events.
- Agent and LLM token streams run on worker threads, so one user's stream no longer
  blocks the event loop for everyone else.
- Next.js chat: the DSA control panel (critic / reflection / parallel / agent) and the
  live reasoning view are wired into the main chat. The sidebar refreshes after every
  reply. Fact keys and conversation ids are URL-encoded. Dead chat components removed.

### RAG
- Hybrid search adds BM25 keyword-only hits (same user only) instead of only re-scoring
  vector hits. The BM25 index is rebuilt after uploads and deletes and every
  `RAG_BM25_TTL` seconds. `rank_bm25` is now actually installed.
- Fixed `TypeError` on tied retrieval scores; added the missing `get_cached_answer` /
  `get_context_for_document`; Corrective-RAG verification (`RAG_CRAG=1`) wired in.

### Monitoring
- LLM token usage and estimated cost are recorded for every Groq call
  (`llama_agent_llm_tokens_total`, `llama_agent_llm_cost_usd_total`, and the
  `/monitoring/dashboard` cost section). This uses current Groq list prices and can be
  overridden with `GROQ_PRICING`.
- Request metrics use route templates (bounded label cardinality).
- `ApiDown` now fires when the API is down (`up == 0`), not only when the target
  disappears. New `HighLLMSpend` alert.
- Compose binds Grafana/Prometheus/Phoenix to `127.0.0.1` (reachable locally, not publicly).

### Deployment
- Fixed the Postgres password mismatch: `DATABASE_URL` carries no password; it is
  injected from `POSTGRES_PASSWORD(_FILE)` in Compose, k8s and the Streamlit UI.
- Ingress: a separate non-rewriting Ingress for `/ws` (WebSocket timeouts) and
  `/streamlit` (served under `--server.baseUrlPath=streamlit`).
- Nginx: generates a self-signed cert when none is provided (`SSL_CN`); proxies
  `/openapi.json`.
- `.dockerignore` fixed (inline comments made it ineffective, so secrets/uploads could
  enter the image).
- Postgres backup CronJob fixed (it exited 127); dumps are written atomically and
  rotated (7 kept).
- CD: the workflow used commit-labelled `:<git sha>` image tags with `kubectl set image`;
  registry-level tag immutability was not enforced. Secrets are passed via env, a frontend typecheck/lint/build
  job was added, tests install `requirements.txt` and report coverage.
- `k8s/deploy.sh`: namespace first, waits for cert-manager/ESO CRDs, builds Secrets
  from `secrets/*.txt` and fails on missing or placeholder values.
- k8s API memory raised (512Mi → 1.5Gi limit); uploads use an emptyDir (documents live
  in ChromaDB). Streamlit runs 1 replica (in-process sessions).

### Dependencies & runtime
- **Python 3.11 is now required** (Docker image and CI). Python 3.10 reaches end-of-life in
  October 2026, and the security fixes below (Pillow 13, Streamlit 1.66) need 3.11 or newer.
- `python-jose` → `PyJWT` 2.15.1. python-jose is unmaintained and has an unfixed HMAC/RSA
  key-confusion bug (PYSEC-2026-4298). Dropping it also removes `ecdsa` (PYSEC-2026-1325).
  Existing tokens stay valid (same HS256 format).
- `arize-phoenix` → `arize-phoenix-otel`. The API only uses the tracing client; the Phoenix
  UI runs as its own container. This removes the strawberry-graphql and pydantic-ai-slim
  CVEs. It also fixes tracing on Python 3.11, where the full package's `phoenix/__init__`
  crashed at import, so tracing was silently switched off.
- Pillow 13.0.0 (35 CVEs), Streamlit 1.66.1, mcp 1.30.0 (CVE-2026-59951),
  opentelemetry-instrumentation-fastapi 0.66b1 → opentelemetry-api 1.45.1 (CVE-2026-114603).
- CI: `pip-audit` ignores transformers PYSEC-2026-4174 (no upstream fix; it only affects
  `load_custom_generate`, which this project never calls). `.gitleaksignore` records one
  reviewed false positive (a `kubectl wait --for=condition=…` flag in `k8s/deploy.sh`).

## [3.2.0] - 2026-08-13

### Added
- **OptimizedRAG** — production RAG pipeline replacing the basic retriever, with 7 optimizations: hybrid search (BM25 + dense vectors), cross-encoder reranker, contextual retrieval with semantic chunking, query decomposition, corrective RAG (CRAG), conversational retrieval, and a semantic cache. Activated via `USE_OPTIMIZED_RAG=true` (set in `k8s/api.yaml` and `docker-compose.yml`).

### Changed
- CI builds and pushes `ravneet231/llama-agent` on every push to `main`. *(Correction: the
  manifests actually pinned `:v7` with `IfNotPresent`, so new builds were not rolled out;
  fixed in 3.3.0 with `:<git sha>` deploys.)*
- ChromaDB ONNX embedding model is pre-downloaded at image build time (CI has fast network) so runtime pods no longer re-download it on cold start.

### Fixed
- Semantic Cache now actually hits on repeat questions (it previously embedded the answer instead of the query, so the cache never matched).
- GitHub Actions Docker build no longer `COPY`s a gitignored local model dir, so the build succeeds in CI.

## [3.1.0] - 2026-07-23

### Added

#### Testing
- End-to-end tests (`tests/test_e2e.py`)
  - Authentication flow tests
  - Chat flow tests
  - RAG pipeline tests
  - Security flow tests
  - Memory flow tests
  - Monitoring flow tests
- Security tests (`tests/test_security.py`)
  - SQL injection tests
  - XSS protection tests
  - Input validation tests
  - Authentication security tests
  - Rate limiting tests
  - File upload security tests
  - CORS tests

#### Security
- Security hardening module (`modules/security_hardening.py`)
  - Input sanitization (SQL injection, XSS, command injection)
  - Filename sanitization (path traversal, special characters)
  - Brute force protection
  - Security headers (HSTS, CSP, X-Frame-Options)
  - Audit logging
  - CSRF protection

#### Performance
- Caching module (`modules/cache.py`)
  - In-memory cache with TTL
  - Redis cache support
  - Response caching
  - Query result caching
  - Embedding caching
  - Cache statistics

#### Monitoring
- Advanced monitoring module (`modules/advanced_monitoring.py`)
  - Custom alerts (email, Slack, webhook)
  - Business metrics tracking
  - Cost tracking (Groq API spending)
  - SLA monitoring
  - Alert deduplication
  - Monitoring dashboard

#### Database
- Database improvements module (`modules/database_improvements.py`)
  - Migration manager (Alembic-like)
  - Backup strategy
  - Connection pooling
  - Query optimizer
  - Database health checks
  - Initial migrations (users, chat_history, documents, api_keys)

#### CI/CD
- CI/CD improvements module (`modules/cicd_improvements.py`)
  - Feature flags manager
  - A/B testing support
  - Deployment manager
  - Rollback capability
  - Deployment history

#### Documentation
- CHANGELOG.md (this file)
- CONTRIBUTING.md
- Updated README.md with new features

### Changed
- Enhanced GitHub Actions workflow with better error handling
- Improved test coverage

## [3.0.0] - 2026-07-23

### Added
- Phoenix (Arize AI) observability
- OpenTelemetry integration
- ChromaDB vector store
- Advanced RAG features (re-ranking, sub-question decomposition, router engine)
- Security hardening (file validation, rate limiting)
- Monitoring dashboards (Prometheus, Grafana)
- Loki + Promtail log aggregation
- 11 Docker containers
- CI/CD pipeline (GitHub Actions)
- REST API (FastAPI)
- WebSocket support
- JWT authentication
- API documentation

### Changed
- Replaced Langfuse with Phoenix for observability
- Updated Docker networking for Phoenix connectivity

### Fixed
- ChromaDB ONNX embedding model download in Docker
- Phoenix traces not showing (network isolation issue)
- Web container network configuration

## [2.0.0] - 2026-07-22

### Added
- ChromaDB vector store for semantic search
- Advanced RAG features
- Re-ranking with CrossEncoder
- Sub-question decomposition
- Router query engine

### Changed
- Improved document chunking
- Enhanced search accuracy

## [1.0.0] - 2026-07-21

### Added
- Initial release
- Streamlit chat interface
- Groq API integration
- File upload support
- Basic RAG pipeline
- PostgreSQL database
- Redis caching
- Docker setup

---

## Version History

| Version | Date | Description |
|---------|------|-------------|
| 3.1.0 | 2026-07-23 | Production hardening (tests, security, monitoring) |
| 3.0.0 | 2026-07-23 | Phoenix observability + advanced RAG |
| 2.0.0 | 2026-07-22 | ChromaDB + advanced features |
| 1.0.0 | 2026-07-21 | Initial release |
