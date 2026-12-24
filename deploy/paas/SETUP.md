# SETUP - one step at a time

**Do not start a step until the previous one reports green.** When two things fail
together you cannot tell which one caused it, and you will spend an evening on the
wrong half.

Every step ends with a **check** you can run in a browser or a terminal. If the check
does not pass, stop and fix it there; later steps assume it.

---

## Step 1 - Neon (Postgres)

1. Go to **neon.tech**, sign up with GitHub. No card.
2. **Create project**: name `llama-agent`, Postgres 16, region **closest to you**.
   Note which region: the Render service in step 3 must use the matching one.
3. Open **Connect** (top-left green button). You get a dialog like this:

   ```
   Branch            production
   Compute           Primary  [Active]
   Database          neondb
   Role              neondb_owner
   [ ON ]  Connection pooling          <-- TURN THIS OFF
   postgresql://neondb_owner:***@ep-bold-truth-amymidkz-pooler.c-5.us-east-1.../neondb?sslmode=require&channel_binding=require
   ```

4. **Turn "Connection pooling" OFF.** With it on, the host contains `-pooler`, which
   is PgBouncer in transaction mode. `asyncpg` uses prepared statements and PgBouncer
   reuses backend connections, so you get
   `prepared statement "__asyncpg_stmt_x__" already exists` - intermittently, under
   load, long after the deploy looked fine. The application sets no
   `statement_cache_size`, so it cannot work around this.

5. Click **Copy snippet**. It is `postgresql://...` and carries the password.

6. **Three edits are mandatory.** Each one fails on its own, and two fail quietly:

   | Edit | From | To | Why |
   |---|---|---|---|
   | scheme | `postgresql://` | `postgresql+asyncpg://` | the app builds an async engine; nothing rewrites the scheme |
   | query | `?sslmode=require&channel_binding=require` | `?ssl=require` | `asyncpg==0.31.0` rejects **both** `sslmode` and `channel_binding` with `TypeError: connect() got an unexpected keyword argument` |
   | host | `...-pooler.c-5...` | `...c-5...` (no `-pooler`) | see step 4 |

   Result:

   ```
   postgresql+asyncpg://neondb_owner:PASSWORD@ep-bold-truth-amymidkz.c-5.us-east-1.aws.neon.tech/neondb?ssl=require
   ```

7. **Do not set `POSTGRES_PASSWORD` alongside it.** `modules/secrets.py:74`
   overwrites the password already in the URL whenever that variable is non-empty.
   With no secret file on a PaaS, the URL must be the only source of truth.

**Check:** no `psql` needed. In the Neon left sidebar open **SQL Editor**, run
`select 1;`, and confirm one row comes back with `1` in it.

If you do have `psql`, the same check from a terminal:

```bash
psql "postgresql://neondb_owner:...@ep-....neon.tech/neondb?sslmode=require" -c "select 1;"
```

> **Free tier note:** Neon scales to zero after ~5 minutes idle, and Render's free
> instances sleep after 15. Stacked, the first request of the day can take 60 s.
> That is two sleeps, not a fault.

---

## Step 2 - Upstash (Redis)

1. **upstash.com**, sign up with GitHub. Free tier, no card.
2. **Create Database**: name `llama-agent`, region matching step 1, **TLS enabled**.
3. Scroll to **REST API / Connect** - choose the **`rediss://`** endpoint, not `redis://`.

   ```
   rediss://default:AXxxYYY@stunning-cat-12345.upstash.io:6379
   ```

**Check:** `redis-cli -u "rediss://default:...@....upstash.io:6379" ping` returns `PONG`.

> **The trap:** a plain `redis://` URL does not error. `modules/memory` catches the
> connection failure and falls back to a per-process JSON file. Facts appear to work
> in a demo, then vanish. If `remember`/`recall` behaves oddly in production, check
> the scheme first.

---

## Step 3 - Render (the API)

This is the long one. Everything else is shorter.

1. **render.com**, sign up with GitHub, connect the `llama-agent` repository.
2. **New → Blueprint**, pick the repo. Render reads `render.yaml` **from the
   repository root** and shows two services: `llama-agent-api` and `llama-agent-mcp`.
   (It must be at the root - Render does not look inside subdirectories for it.)
3. It asks for every `sync: false` variable. Paste from step 1 and 2, plus
   `GROQ_API_KEY`.
4. Deploy. First build takes **10-15 minutes** (it downloads the ONNX reranker).

**Check:**

```bash
curl -s https://YOUR-API.onrender.com/health
```

JSON with `"status":"ok"` means green. If it times out, the service is asleep -
retry once after 60 s before concluding anything.

**If it fails to boot, the log tells you which secret is missing.** The app refuses
to start in `production` without `JWT_SECRET_KEY`; that is deliberate.

> **Expect this:** free instances sleep after 15 minutes. The first request after
> that takes ~50 s to wake, plus the reranker warm-up. It is not broken.

---

## Step 4 - Railway-hosted ChromaDB

The Render API needs a shared, durable vector index. Its local fallback is not
persistent on Render's filesystem. Railway hosts Chroma on a persistent Volume;
a small authenticated gateway gives Render a public HTTPS endpoint while keeping
the Chroma backend private. Check Railway's current service and volume pricing
before deploying.

**Important auth detail:** the pinned Chroma image runs the Rust `chroma run`
frontend. Its Python `CHROMA_SERVER_AUTHN_PROVIDER` and
`CHROMA_SERVER_AUTHN_CREDENTIALS` variables do not enable auth there. The gateway
in `deploy/paas/railway-chroma-gateway` enforces the Bearer token instead. Do not
create a public domain for the Chroma backend.

1. Create the Chroma Railway service from
   `deploy/paas/railway-chroma/Dockerfile` (root directory
   `deploy/paas/railway-chroma`). The server listens on port `8000`.
2. Attach a Railway Volume at **`/chroma/chroma`**. Keep Chroma on private Railway
   networking only. From this dedicated Chroma service's Networking panel, copy
   its exact private hostname; do not use the API, MCP, or Phoenix service hostname.
3. Create a second Railway service from
   `deploy/paas/railway-chroma-gateway/Dockerfile` (root directory
   `deploy/paas/railway-chroma-gateway`). Set its variables:

   ```text
   CHROMA_GATEWAY_TOKEN=<64-character-random-hex-token>
   CHROMA_UPSTREAM_HOST=<Chroma private hostname>
   CHROMA_UPSTREAM_PORT=8000
   ```

   Generate a token locally with `python -c "import secrets; print(secrets.token_hex(32))"`.
   Do not paste it into chat or commit it. Give the gateway a public HTTPS domain
   targeting port `8080`; do not expose the Chroma backend.
4. In Render's API environment set `CHROMA_SERVER_URL=https://<gateway-domain>` and
   `CHROMA_SERVER_TOKEN` to the same token as `CHROMA_GATEWAY_TOKEN`. Save and
   redeploy the API. The API sends a Bearer header; the gateway validates it before
   forwarding over Railway private networking.
5. In a private browser window, request
   `https://<gateway-domain>/api/v2/auth/identity` without a token. It must return
   `401`. `/health` returns `200` for Railway's liveness probe. Do not upload
   documents until the `401` check passes.

**RAG persistence test:** upload a small, non-sensitive `.txt` file with a
distinct fact, ask about it and verify the answer cites the file. Restart or
redeploy the Render API (leave Chroma and its Railway Volume running), then ask
again. The surviving answer and citation confirm indexed chunks persisted.

---

## Step 5 - MCP server (public web service, Bearer-authenticated)

**Render stopped offering Private Services on the free plan**, and a blueprint is
all-or-nothing, so `type: pserv` failed the entire deploy with
`service type is not available for this plan` - the API included. It now runs as a
free **web** service. The URL is public, but the MCP process requires a Bearer token
on both `/sse` and `/messages/` and fails production startup if its token is missing,
a placeholder, or shorter than 32 characters.

1. Generate one random secret locally:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

   Keep it in your password manager; do not commit it or paste it into logs/issues.
2. Set `MCP_AUTH_TOKEN` to that exact same value in the **API** and **MCP** Render
   services. `render.yaml` declares it as `sync: false` in both. Also set `REDIS_URL`
   on the MCP service (the same Upstash URL used by the API) so request limits are
   shared across MCP replicas; without Redis, the limiter falls back to process-local
   memory.
3. Wait for both services to show **Live**. Copy the MCP URL, usually
   `https://llama-agent-mcp.onrender.com`.
4. On the **API** service, set `MCP_SERVER_URL` to the SSE endpoint:

   ```
   https://llama-agent-mcp.onrender.com/sse
   ```

   The `/sse` suffix matters - it is the transport path, not the root. Redeploy the
   API after changing its URL or token.

**Checks:** a request without a token must be rejected, and the API's authenticated
MCP client must connect successfully:

```bash
curl -i https://llama-agent-mcp.onrender.com/sse
# expect HTTP 401
curl -i https://YOUR-API.onrender.com/mcp/status
# expect JSON with "connected": true and the seven advertised tools
```

The default MCP limit is 60 HTTP requests/minute and 1,000/hour per client address
seen by the server; set `MCP_RATE_LIMIT_PER_MINUTE` or
`MCP_RATE_LIMIT_PER_HOUR` on the MCP service to tune it. The shared Bearer token is
not a per-user credential: direct clients need the token, and operators must protect
and rotate it on both services together. The API's `POST /mcp/tools` also requires a
logged-in user.

> **The API boots without the MCP connection settings.** `MCP_SERVER_URL` is read
> when `/mcp/*` is called, not at startup (`modules/mcp_client.py`). Missing or
> mismatched URL/token settings make those MCP calls fail, rather than exposing an
> unauthenticated server.

## Step 6 - Vercel (the frontend)

1. **vercel.com**, sign up with GitHub.
2. **Add New → Project**, pick `llama-agent`.
3. **Root Directory: `frontend`.** This is the field people miss - there is no
   `package.json` at the repository root, so a default import fails to build.
4. Environment variable: `NEXT_PUBLIC_API_URL` = your Render API URL (step 3).
5. Deploy.

**Check:** the site loads, you can register, and the browser console shows requests
going to `onrender.com`, not `localhost`.

> **If login fails with a CORS error,** the API's `CORS_ORIGINS` does not include your
> Vercel domain. CORS was hardened from `["*"]` in November, so this is expected and
> correct - add the exact origin.

---

## Step 7 - Grafana Cloud: Prometheus **and** Grafana

**This one step covers two of the thirteen services.** Grafana Cloud runs Prometheus
for you; there is no separate Prometheus server to deploy, and no config file to
upload if you use the managed scrape.

1. **grafana.com**, sign up free. Stack: `llama-agent`.
2. **Connections → Add new connection → Metrics → "Scrape a public endpoint"**.
3. URL: `https://YOUR-API.onrender.com/metrics`
4. Save, then wait ~1 minute and open **Explore**: query `llama_agent_chat_seconds_count`.

**Check:** the target shows **UP** and the metric returns a number.

> **If the scrape gets 403:** `METRICS_ALLOW_PROXIED=1` is not set. `api.py:2727`
> refuses proxied requests by default and Render proxies everything. The blueprint
> sets it, but check the dashboard if you created the service by hand.
>
> **If it returns 0 series:** the API is asleep. Metrics are only exported while the
> process is running, so a slept instance has nothing to scrape.

**Import the hosted dashboard:** use `deploy/paas/grafana-dashboard.json` below.
`config/grafana/dashboards/` contains the separate local-Compose dashboard files.
In Grafana Cloud, open **Dashboards → Import**, upload the PaaS JSON, select your
Prometheus data source, and import. The JSON is a repository artifact; Grafana
Cloud does not update it automatically when this repo changes.

**Loki (service 9):** Grafana Cloud gives 50 GB. Ship logs with the Render log
drain, or skip it - the platform's own log viewer covers the same ground. `promtail`
is not deployed; there is no host to run it on.

---

### The dashboard

There is no need to build the dashboard panel by panel: the repository ships
the complete 32-entry Grafana JSON, including the Document RAG section:

```
deploy/paas/grafana-dashboard.json
```

The complete import-ready copy is also available at
`deploy/paas/grafana-dashboard-showcase.json` for copy/paste or sharing. A test
keeps both files identical; the first path remains the canonical source.

In Grafana: **Dashboards -> New -> Import -> Upload JSON file** -> pick either
file -> choose `grafanacloud-<yourstack>-prom` as the data source -> **Import**.
Grafana keeps imported dashboards separate from this repository, so later JSON
fixes do not arrive automatically. Re-import the same UID (`llama-agent-api`)
and choose **Overwrite** when Grafana asks to replace the existing dashboard.
The RAG runtime/retrieval/cache/citation panels also require an API deployment
that includes the corresponding metric instrumentation; their live series begin
only after that version is running and the relevant RAG operation occurs.

What it shows, and what each number actually proves:

| Panel | Meaning / limits |
|---|---|
| API scrape health | Prometheus `up` for the `/metrics` scrape only. Grafana Cloud managed scraping is matched by `scrape_job="llama-agent-api"`; self-managed Prometheus falls back to `job="llama-agent-api"`. It does **not** prove the database, Redis, or MCP are healthy. |
| API request rate, 5xx rate, response codes | Requests excluding `/health` for the headline rate; status panels include all instrumented routes. |
| Chat p90, TTFT p90, chat p50/p90/p99 | End-to-end `/chat/stream` timings; percentiles need enough samples and are not an SLO guarantee from a small smoke test. |
| Specialist agent invocations / p90 latency | Invocation panel shows completed calls per rolling 5-minute window for research, coder, writer, analyzer, and planner; latency is a rolling p90. The count is easier to read at demo-scale traffic than req/s. |
| Specialist agent outcomes | Completed call counts per rolling 5-minute window (`ok`, `failed`, `cached`, `error`, `cancelled`); this is an event count, not a success percentage. `increase()` can return fractional estimates between scrapes. |
| Chat invocations / p90 by route | Invocation panel shows calls per rolling 5-minute window. `general` is direct/default chat, `agent` is a specialist route, and `team` is `@team`; these are chat routes, not agent labels. |
| MCP tool calls by outcome / p90 by tool | `/mcp/tools` call counts per rolling 5-minute window and end-to-end p90 by tool, including MCP `isError`, timeout, unavailable, and unexpected errors; names are bounded and prompts are never labels. |
| Redis cache hit rate / read outcomes | Reads through `modules.redis_store.get_json` only. Read errors are separate; this is distinct from document-answer caching in the RAG layer. |
| LLM spend and token counts | Estimated cumulative spend by model and token counts over the selected range. No unlabelled synthetic `Value` series is added. |
| Process memory | API process resident memory; PaaS does not expose the host's CPU/memory metrics. |
| Agent grounding & citation failures | The grounding count is from the generic multi-agent numeric/tool-grounding path, not document RAG. Citation failures are failure-only. Keep this panel outside RAG-quality claims. |
| RAG runtime profile | Startup-selected mode, Chroma/local store, reranker backend, CRAG, hybrid search, semantic cache, contextual summaries, and decomposition. This is configuration, not a live dependency health check. |
| Document Q&A responses | POST `/documents/ask` HTTP responses by status. A 200 proves the route returned, not that retrieval or the answer was correct. |
| RAG retrieval outcomes / latency / chunks | Instrumented document-context passes: hit/empty/error, retrieval latency, and chunks placed in the answer context. A hit does not prove relevance; percentile panels need enough traffic. |
| RAG answer-cache lookups | Hit/miss/error counts for the per-process exact-answer memory cache and the RAG layer cache; unexpected layer labels are bounded as `other`. That second cache is semantic in OptimizedRAG and exact-query in SimpleRAG. Both are distinct from the Redis JSON-cache panels; a cache hit bypasses fresh retrieval and does not create new CRAG or citation-check events. |
| CRAG verdicts | Selected-range counts of actual verifier decisions (`supported`, `unsupported`, `unsure`). Short or cached answers may not run the verifier; these counts are not an answer pass rate and `increase()` estimates can be fractional between scrapes. |
| Citation checks / source-match share | Valid/invalid/unsourced checks and the share whose file/chunk existed in retrieved excerpts. This checks citation membership, not semantic entailment; no checks is shown as no value. |

The JSON defaults to the **last 6 hours**. For a live smoke-test screenshot,
select **Last 1 hour** (or Last 6 hours if you need more context). The Chat p90
and TTFT stat cards use a rolling 10-minute sample window, so send a fresh
streamed chat shortly before capture. A zero/no-value panel can be the honest
result when that feature has not run; don't create fake traffic or label a small
smoke-test sample as production throughput. For a credible performance claim,
record the environment, model, time range, request count, and workload; collect
enough real requests per route (for example, 20+) and call the result a
controlled test, not a production SLO.

**Live smoke-test / screenshot checklist:**

1. Import or overwrite UID `llama-agent-api` from this JSON. Confirm the API
   scrape-health tile reads `UP`; if request-rate panels are empty while it is
   `UP`, that means there has been no recent app traffic, not that the scrape
   itself is broken. Managed Grafana Cloud assigns a generated `job` label, so
   the dashboard matches its configured `scrape_job`; self-managed Prometheus
   uses the `job` fallback from `deploy/paas/prometheus.cloud.yml`.
2. Send a few non-sensitive synthetic questions through the deployed UI: one
   direct/default question, one specialist-agent question, and one `@team`
   request. If MCP is enabled, make one authenticated MCP tool call too. These
   are real model calls and may incur provider usage/cost.
3. If Upstash is configured, exercise a read path twice in the same conversation
   so Redis can emit a miss/hit; the Redis panels will show `error` if the cache
   is unreachable. Wait at least two scrape intervals (30 seconds each in the
   supplied Prometheus config) before judging rate/percentile charts.
4. For RAG, ask one fresh question through **Documents → Ask** (not the generic
   agent chat) after confirming the optimized startup log. The document-Q&A,
   retrieval, citation, and CRAG panels describe different stages: a 200 is only
   request activity, `hit` means excerpts were returned, and CRAG counts only
   answers the verifier actually checked. Do not induce errors just to create
   failure-series screenshots.
5. For a README capture, close the Ask Assistant banner, set the 1h/6h range,
   enter Grafana kiosk mode (`?kiosk`) and browser full-screen (F11). Capture a
   direct screenshot rather than a photo of the monitor; crop/hide the tenant
   URL and browser tabs, and ensure no prompts, personal data, or credentials
   are visible.

> The dashboard's `llama_agent_*` queries are checked against
> `modules/prometheus_metrics.py` by `tests/test_grafana_dashboard.py`. A typo'd
> metric name silently renders an empty panel, so this is tested in CI.

## Step 8 - Phoenix (traces)

**Phoenix Cloud was retired by Arize.** `app.phoenix.arize.com` now shows
"Phoenix Cloud is now closed" and points at a support@arize.com migration offer.
So Phoenix runs as a third Render service instead - the same image, self-hosted.

It is already in `render.yaml`, so the blueprint creates it with the others.

1. Wait for `llama-agent-phoenix` to show **Live**. Copy its URL.
2. On the **API** service set:

   ```
   PHOENIX_ENDPOINT = https://llama-agent-phoenix.onrender.com/v1/traces
   ```

   The `/v1/traces` suffix is the OTLP HTTP path. Without it the exporter posts
   to the UI root and every span is dropped.
3. Redeploy the API.

**Check:** the API log should now say

```
📡 Phoenix tracing active → https://llama-agent-phoenix.onrender.com/v1/traces
```

where it previously said `Phoenix tracing skipped: phoenix does not resolve`.
Then send one message in the UI and open the Phoenix URL - a `POST /chat/stream`
span with child `GroqLLM.chat` spans appears within ~10 s.

> **Traces do not survive a restart.** Storage is SQLite inside the container, and
> the free tier replaces the container on every deploy (and after 15 min idle).
> That is a demo limitation, not a misconfiguration. To persist, set
> `PHOENIX_SQL_DATABASE_URL` to a Postgres - **a different database from the
> app's**, or Phoenix will create its tables next to the app's.
>
> **Phoenix has no authentication.** Anyone with the URL can read every trace,
> prompts and completions included. Fine for a demo, not for real users.

## After all eight

| Working | Not working, by design |
|---|---|
| API, frontend, RAG, agents, MCP | uploads across redeploys |
| metrics in Grafana Cloud | node/system metrics (no host to read) |
| traces in Phoenix | `@team` runs over ~60 s (platform timeout) |
| logs in Grafana Cloud | fast cold starts |

**Wrong about none of it, cheap about all of it.** The honest summary is that this
gets you a live URL for $0, and costs you persistence, warmth and `@team`.
