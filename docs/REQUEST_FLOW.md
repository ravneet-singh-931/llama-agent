# Request Flow: what happens when a user asks a question

`ARCHITECTURE.md` shows the *system*: containers, data flow, security layers.
This file shows *one request*, line by line, through the actual code. It is the
"where do I start reading" document.

The function names are the durable references; line numbers shift as `api.py`
changes. The route-table line numbers below were checked against the source during
the 2026-11-10 documentation pass. Search by the route decorator or function name
if a later edit moves them.

---

## The three ways in

| entry | route | line | who uses it |
|---|---|---:|---|
| REST chat | `POST /chat` (`chat`) | 1833 | anything that wants one JSON answer |
| Streaming chat | `POST /chat/stream` (`chat_stream`) | 2041 | the frontend, which renders tokens as they arrive |
| WebSocket | `/ws/{user_id}` (`websocket_endpoint`) | 1334 | live chat, pushed from the server |

There is also `POST /documents/ask` (2673) — the same retrieval machinery,
narrowed to **the caller's own document set** (`_user_rag(_request_uid(user))`),
not to a single file: `SearchRequest` carries only `query` and `top_k`, so there is
no `document_id` to narrow by.

---

## `POST /chat`, step by step

```python
async def chat(request, http_request, user = Depends(optional_auth)):
```

**1. Who is asking.** `optional_auth` (not `require`) — the endpoint works
logged-out. `_request_uid(user)` turns the user (or the guest cookie) into an
owner id. Every document lookup after this is scoped to that id; that is the
mechanism behind "one user cannot retrieve another user's document".

**2. Rate limit and brute force.** `require_api_key()` and the middleware layer
from `modules/security.py` / `security_hardening.py` run before the body matters.

**3. Input screening — audit, not blocking.** Two checks, and the comments here
matter because the names suggest more than they do:

- `strip_html_vectors()` is **destructive** (it HTML-escapes quotes and braces),
  so it is used only as a *signal*: if it changes the message, an audit entry is
  written, and then the **original** text is used so the agent is not degraded.
  It is explicitly **not** prompt-injection defence.
- Prompt-injection detection is also **audit only, non-blocking**. The real
  structural defence lives in the agent modules (`PROMPT_INJECTION_GUARD` plus
  delimiters around untrusted text).

This is a place where a reader could easily assume "we sanitise input" and be
wrong. The protection is real; it just is not here.

**4. Retrieve.** `rag.get_context(query)` runs in a thread
(`asyncio.to_thread`) under `asyncio.wait_for(..., timeout=DOWNSTREAM_TIMEOUT)`.
Two reasons, both important: retrieval is **blocking** (so a thread, or the event
loop stalls for every other user), and it is **bounded** (so a slow vector store
cannot hold a request open forever).

**5. Which path?** The request then goes one of three ways:

| condition | path |
|---|---|
| the message looks like a **document question** | `modules/doc_answers.py`, with follow-up tracking so "what about the pricing column?" still knows the topic |
| the message names a **specialist** intent | `route_multi_agent()` → one agent, or all matched agents concurrently via `run_agents_parallel` (`api.py:1601`) |
| otherwise | plain RAG + the general agent |

**6. Answer, then post-checks.** Grounding (`modules/grounding.py`) and citations
(`modules/citations.py`) run on the answer. These exist because a model will
happily invent a number; the check is what makes "the figure is supported by the
source" a claim the system can make.

**7. Record.** Memory (`ConversationMemory`) and metrics, then the response.

---

## `POST /chat/stream` — same, but with a reason to be different

Same steps, but the answer is yielded as server-sent events. Two consequences
that matter when reading it:

- **Errors cannot change an HTTP status after streaming begins.** The current
  `chat_stream()` source has exception handlers that log failures and yield
  user-facing apology text as ordinary `data:` chunks; they do not emit a
  distinct `event: error` for those paths. A client therefore cannot identify
  those failures by event type alone; it must inspect the payload. These are
  source observations, not a fresh stream test from this documentation pass.
- **Backpressure is real.** A slow client leaves the generator suspended.

The repository contains parity tests for both routes. The original test design
compared the routes to each other, which could not catch a bug they shared; use
the assertions and fixtures in those tests rather than treating a historical
green result as a current suite run.

---

## The WebSocket

```python
@app.websocket("/ws/{user_id}")   # api.py:1334
```

The path contains a `user_id`, and **it is ignored**. Identity resolution is:
a valid single-use ticket (`?ticket=`, 60 s), an access token (`?token=`), the
access-token cookie, then a guest identity (cookie-backed if present, otherwise
new). An explicitly supplied invalid/expired ticket or token is rejected with
WebSocket code `1008`; an absent credential falls back to a guest identity rather
than closing the socket.

The short-lived ticket exists because a browser cannot set an `Authorization`
header on a WebSocket handshake, and putting a real JWT in a URL can expose it
in access logs and browser history. The frontend requests a ticket from
`POST /ws/ticket` (`api.py:1324`), which requires `get_current_user`, and uses
that disposable credential when issuance succeeds. If the request fails, the
frontend falls back to a socket URL without a ticket; the handler then uses a
valid access-token cookie or creates a guest identity.

The endpoint has no explicit `Origin` validation. The security review records a
bounded potential cross-site WebSocket risk for a logged-in victim; it is not a
reproduced live exploit, and the ticket route's authentication should not be
confused with CORS as an authorization control. See
[`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) section S9.2.

---

## Where a beginner should read, in order

1. `modules/rag.py` (353 lines) — the whole RAG idea, small.
2. `api.py` `chat()` at 1833 — read only until step 5 above.
3. `modules/doc_answers.py` — how a document question is actually answered.
4. `multi_agent.py` `MultiAgentOrchestrator.route_task` (1448) — how a specialist
   is chosen, and why the task is delimited as untrusted data inside the prompt.
5. `modules/agent_tools.py` — the tool loop, and why it is bounded.
6. `rag_optimizations.py` **last** — 1704 lines of accumulated improvements; it
   is far easier to read once the baseline makes sense.

---

## Things that surprise people

| surprise | why |
|---|---|
| `/chat` works logged out | `optional_auth`, not `require_auth` |
| `user_id` in the WebSocket URL does nothing | identity comes from the credential (ticket → token → cookie); the path value is kept only for URL compatibility |
| a URL can be a credential | that is what `?ticket=` is — hence single-use, 60s |
| tests use SQLite, production uses Postgres | so "tests pass" does not prove the production DB path |
| `strip_html_vectors` does not sanitise the message | it is a signal; the original text is used |
| `optimistic`-looking `except: pass` everywhere | `modules/silent.py` exists to make each one state what it swallows |
| the WebSocket has **no explicit `Origin` check** | `POST /ws/ticket` requires an authenticated user, but the socket also has a cookie fallback; the security review records a bounded potential cross-site risk for a logged-in victim, not a reproduced live exploit. See [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) §S9.2. |
| the app-level rate limit is **bypassable with a header** | `get_client_ip` (`modules/security_hardening.py:637`) trusts `X-Forwarded-For` unconditionally and reads entry `[0]`, while nginx *appends* with `$proxy_add_x_forwarded_for` — so `[0]` is client-chosen. Read `[-1]`, or only trust the header from a known proxy |
