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

## Step 5 - MCP server (public web service)

**Render stopped offering Private Services on the free plan**, and a blueprint is
all-or-nothing, so `type: pserv` failed the entire deploy with
`service type is not available for this plan` - the API included. It now runs as a
free **web** service: same image, same command, no plan restriction.

1. Wait for both services to show **Live** in the blueprint.
2. Copy the MCP service URL: `https://llama-agent-mcp.onrender.com`
3. On the **API** service, set `MCP_SERVER_URL`:

   ```
   https://llama-agent-mcp.onrender.com/sse
   ```

   The `/sse` suffix matters - it is the transport path, not the root.
4. Redeploy the API.

**Check:** open `https://YOUR-API.onrender.com/mcp/status`. You should get JSON with
`"connected": true` and a list of five tools.

> **The API boots without this.** `MCP_SERVER_URL` is read when `/mcp/*` is called,
> never at startup (`modules/mcp_client.py:29`), so a wrong value costs you a 5 s
> timeout on one endpoint, not a failed deploy.
>
> **Exposure, stated plainly:** `mcp_agents_server.py` has no authentication. Anyone
> with the URL can open `/sse` and run agents on your Groq quota. `POST /mcp/tools`
> on the API does require a logged-in user, so demo it there rather than against the
> raw endpoint.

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

**Import the dashboards:** `config/grafana/dashboards/` holds the JSON. Grafana →
Dashboards → Import → upload. They use the same metric names, so they work unchanged.

**Loki (service 9):** Grafana Cloud gives 50 GB. Ship logs with the Render log
drain, or skip it - the platform's own log viewer covers the same ground. `promtail`
is not deployed; there is no host to run it on.

---

### The dashboard

Importing a dashboard by hand is 12 panels of clicking that nobody should do
twice. The repository ships one instead:

```
deploy/paas/grafana-dashboard.json
```

In Grafana: **Dashboards -> New -> Import -> Upload JSON file** -> pick that file
-> choose `grafanacloud-<yourstack>-prom` as the data source -> **Import**. Grafana
keeps imported dashboards separate from this repository, so later JSON fixes do not
arrive automatically. Re-import the same UID (`llama-agent-api`) and choose
**Overwrite** when Grafana asks to replace the existing dashboard.

What it shows, and why each panel is there:

| Panel | The question it answers |
|---|---|
| App requests/sec (excluding `/health`), 5xx/sec | Product API traffic and failures |
| Chat p90, time to first token | How long a user waits - the histogram buckets carry the product SLOs (10s quick, 90s agent) |
| Request rate by endpoint | Which routes matter |
| Response codes | 4xx vs 5xx after a release |
| Chat latency p50/p90/p99 | The distribution, not an average |
| Agent run time by outcome | ok / failed / cached / error, per agent |
| LLM spend (USD) | Cumulative cost per model at Groq list prices |
| LLM tokens in/out over the selected range | Whether context is growing |
| Container memory | 512 MB limit - the OOM warning |
| Grounding & citations | RAG/citation events in range; application quality, not infrastructure |

The last two are the ones that make this an LLMOps dashboard rather than a
generic API dashboard: one is a property of the process that no trace can
answer, the other is whether the model's answers were actually supported by the
evidence it was given.

> The dashboard's queries are checked against `modules/prometheus_metrics.py` by
> `tests/test_grafana_dashboard.py`. A typo'd metric name renders as an empty
> panel with no error anywhere - it looks like "no traffic yet" rather than
> "this query can never work".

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
