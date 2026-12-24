# Hosting it split across free platforms

**This folder is optional and additive. It changes nothing about the main setup.**

`docker-compose.yml`, the `Dockerfile`s, `config/` and `k8s/` are untouched. If you
run this repository the documented way, ignore everything here.

---

## Which is the real setup?

| | Compose (the real one) | `deploy/paas/` (this folder) |
|---|---|---|
| **Services** | all 13 Compose services | 10 core services hosted, 3 omitted, plus a small Railway Chroma auth gateway |
| **Cost** | $0 locally / ~$5-7 a month on one VPS | depends on provider allowances; Railway storage/usage may be billed |
| **Setup time** | one command | 8 signups, roughly 2 hours |
| **Monitoring** | Prometheus + Grafana + Loki, yours | Grafana Cloud free tier |
| **Uploads** | persist on a volume | originals on Render are ephemeral; indexed chunks live in Railway Chroma |
| **Cold starts** | none | Render free sleeps after 15 min |
| **`@team`** | 90-155 s, works | **may hit the platform timeout** |

**This folder exists because someone asked for a live URL at low or zero cost.**
Most services use free allowances, but Railway's persistent Chroma volume may be
billable. Check the current estimate before deploying. Every reduction is listed
below rather than hidden.

---

## What runs where

Ten hosted, three not deployed. Nothing is deleted; the three still run in Compose.

| # | Service | Platform | Free tier | Reached by |
|---|---|---|---|---|
| 1 | **api** | Render (Docker Web Service) | yes, sleeps 15 min | public HTTPS URL |
| 2 | **mcp-server** | Render **Web Service** (public URL, Bearer-authenticated) | yes | `MCP_SERVER_URL` + `MCP_AUTH_TOKEN` |
| 3 | **frontend** | Vercel | yes, generous | `NEXT_PUBLIC_API_URL` |
| 4 | **postgres** | Neon | 0.5 GB | `DATABASE_URL` |
| 5 | **redis** | Upstash | 10k commands/day | `REDIS_URL` (`rediss://`, TLS) |
| 6 | **chromadb + auth gateway** | Railway (private Chroma image + persistent volume; public token-validating Nginx gateway) | check current usage/volume price | `CHROMA_SERVER_URL` + `CHROMA_SERVER_TOKEN` |
| 7 | **prometheus** | **Grafana Cloud** (managed Prometheus) | 10k series | scrapes your public `/metrics` |
| 8 | **grafana** | **Grafana Cloud** | included with 7 | import `config/grafana/` |
| 9 | **loki** | **Grafana Cloud** | 50 GB logs | platform log drain |
| 10 | **phoenix** | Render Web Service (self-hosted image) | yes | `PHOENIX_ENDPOINT` |

| Not deployed | Why |
|---|---|
| `nginx` (main app ingress) | Vercel and Render terminate TLS and route for the app; a separate Railway Nginx gateway protects Chroma |
| `promtail` | The platform already ships logs; a log drain replaces it |
| `node-exporter` | Reads host `/proc` and `/sys`. On PaaS that is the platform's host, not yours |

**Prometheus and Grafana are not missing from the plan - they are points 7 and 8.**
Grafana Cloud runs Prometheus for you, so there is no separate Prometheus deployment
to do. You point it at your API's URL and import the dashboards that already exist.

---

## Do this in order, one step at a time

Each step is one signup and one verification. **Do not start the next until the
previous reports green** - when two things fail together you cannot tell which one
caused it.

| Step | Do | Green when |
|---|---|---|
| **1** | Neon -> Postgres | you have a `postgresql://` URL and can connect |
| **2** | Upstash -> Redis | you have a `rediss://` URL |
| **3** | Render -> API | `https://<your-api>/health` returns OK |
| **4** | Railway Chroma + token gateway -> vector store | unauthenticated `/api/v2/auth/identity` gets 401; Render RAG request succeeds |
| **5** | Render -> MCP server | missing/invalid Bearer token gets `401`, and the API's `/mcp/status` lists tools using the shared secret |
| **6** | Vercel -> frontend | the UI loads and can log in |
| **7** | Grafana Cloud -> Prometheus + Grafana | a dashboard shows `llama_agent_*` metrics |
| **8** | Phoenix (self-hosted) -> traces | a span appears for one chat request |

Each step's exact fields are in [`SETUP.md`](SETUP.md).

---

## Five things that will break, and why

**1. Uploads vanish on redeploy.** Render's free tier has no persistent disk. Compose
bind-mounts `./uploads`, and this deployment has nowhere to put it. Documents must live
in ChromaDB (the vector store) or object storage. **This is a behaviour change, not a
config detail** - the files a user uploaded yesterday will not be there tomorrow.

**2. `/metrics` returns 403 behind a proxy.** `api.py:2727` refuses proxied requests
unless `METRICS_ALLOW_PROXIED=1`. Render proxies everything, so **you must set that
variable for step 7 to work at all.** Left at the default, Grafana Cloud scrapes a 403
and the graphs are empty.

**3. Redis needs `rediss://`.** Upstash requires TLS. A plain `redis://` URL connects to
nothing, and `modules/memory` silently falls back to a per-process JSON file - so facts
appear to work in a demo and are lost on the next request. The fallback is intentional;
the silence is the trap.

**4. The MCP service has a public URL, so keep its Bearer secret private.** It was
a Render *private* service in the first draft; Render stopped offering those free,
and a blueprint is all-or-nothing, so one line failed the entire deploy. It now runs
as a free **web** service, but both `/sse` and `/messages/` require `MCP_AUTH_TOKEN`.
Set the same random token (at least 32 characters) on the Render API and MCP services;
the MCP process refuses production startup if it is missing, a placeholder, or too
short. Requests are rate limited per client address observed by the MCP app (defaults: 60/minute and
1,000/hour; shared through Redis when configured). The API's `POST /mcp/tools` also requires a logged-in user,
while direct MCP clients must present the Bearer token. Protect and rotate that shared
secret on both services together; it is not a per-user credential.

**5. The API warms the ONNX reranker on boot, and free tiers sleep.** First request
after 15 idle minutes takes roughly 50 s of wake-up plus the warm-up. A visitor clicking
a portfolio link cold sees a page that looks dead. There is no fix on the free tier;
either accept it or pay $7 a month.

---

## Files here

| File | Holds |
|---|---|
| [`../../render.yaml`](../../render.yaml) | API + MCP service definitions. It lives at the **repository root** because Render only reads `/render.yaml` from there |
| [`../../frontend/vercel.json`](../../frontend/vercel.json) | frontend build and routing. It lives in `frontend/` because Vercel must be pointed at that directory - there is no `package.json` at the repository root |
| [`prometheus.cloud.yml`](prometheus.cloud.yml) | scrape config with public URLs, for step 7 |
| [`env.paas.example`](env.paas.example) | every variable, annotated with which step fills it |
| [`SETUP.md`](SETUP.md) | the screen-by-screen walkthrough |
| [`railway-chroma/README.md`](railway-chroma/README.md) | private Chroma backend + volume setup |
| [`railway-chroma-gateway/`](railway-chroma-gateway/) | Bearer-auth Nginx gateway for the public Render-to-Railway path |

Everything else the deployment needs already exists at the repository root. This folder
does not fork any of it.
