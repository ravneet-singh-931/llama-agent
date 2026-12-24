# Cloud hardening — the nine points, and what is actually active

**Moved out of the README, 2026-12-13.**

All nine points are written as committed Kubernetes manifests in `k8s/`. **"Scaffold"
means the manifest and config are present and correct, but it activates only once
*you* supply the corresponding cloud account or credential.** Nothing is provisioned
for you, and no real certificates or keys are issued by this repository.

**Only some are active in the local lab** — no cert-manager, ESO or SSO is installed
there. And **CI does not schema-validate the manifests**, so a manifest that is valid
today could be invalidated by a Kubernetes upgrade without anything failing.

| # | Hardening point | What's in the repo | Status | You must provide |
|---|---|---|---|---|
| 1 | **TLS / HTTPS** | `k8s/cert-manager.yaml` (Let's Encrypt staging/prod + self-signed issuers); every ingress has a `tls:` block + `cert-manager.io/cluster-issuer` | ✅ manifest | A public FQDN (Let's Encrypt can't issue for `.local`); install cert-manager (`CERT_MANAGER=true`) |
| 2 | **SSO / OIDC** | `k8s/oauth2-proxy.yaml` + `oauth2-proxy-ingress.yaml`; Grafana native OAuth env (optional, disabled by default) | 🔧 scaffold | OIDC client ID/secret/issuer → `oauth2-proxy-secret`; enable `OIDC_ENABLED=true` |
| 3 | **Rate-limit / WAF** | `limit-rps`/`limit-rpm`/`limit-connections` + ModSecurity/OWASP CRS annotations on all ingresses | ✅ manifest | ingress-nginx controller built with ModSecurity enabled |
| 4 | **Pin image tags** | CI pushes an immutable `:<git sha>` tag; `k8s/apply-app.sh` renders it into the app Deployments, so each deploy runs exactly that commit's image | ✅ manifest | Nothing (optionally pin to a digest) |
| 5 | **Managed/HA datastores + backups** | `k8s/postgres-backup-cronjob.yaml` (daily `pg_dump` → PVC); PDBs for api/postgres/redis/chromadb/mcp | ✅ manifest | For true HA, use managed Postgres/Redis (see below); backups run as-is |
| 6 | **Secret manager** | `k8s/external-secrets.yaml` (ESO `ClusterSecretStore` + `ExternalSecret`s for AWS SM, GCP alt commented) | 🔧 scaffold | Cloud secret-manager backend + creds; enable `ESO_ENABLED=true` |
| 7 | **HPA / PDB / quotas / NetworkPolicies** | `k8s/api-hpa.yaml`, `k8s/poddisruptionbudgets.yaml`, `k8s/resourcequota.yaml`, `k8s/networkpolicy.yaml` | ✅ manifest | metrics-server (for HPA); enable `NETWORK_POLICY=true` to enforce |
| 8 | **CI → cloud deploy** | `.github/workflows/main.yml` deploy jobs **can** run real `kubectl apply` (guarded by `KUBE_CONFIG`), but are **gated on an `ENABLE_DEPLOY` variable that is not set** — they run and skip every cluster step | ⏸ **parked** | Set `ENABLE_DEPLOY=true`, add a base64 `KUBE_CONFIG` secret and pre-created runtime Secrets, and register a self-hosted runner on the cluster's machine |
| 9 | **Paid / multi-provider LLM** | `modules/model_tiers.py` provider chain + fallback; `LLMConfig.provider_chain`; offline tests | 🔧 scaffold | Paid provider API keys (OpenAI/Anthropic); set `LLM_PROVIDER_CHAIN` |
| 10 | Containers don't run as root | Dockerfile `USER 1000:1000` (code stays root-owned, read-only for the app); `securityContext` in the api, mcp-server, web and frontend Deployments: `runAsNonRoot`, no privilege escalation, drop ALL capabilities, `RuntimeDefault` seccomp | ✅ v3.5.5: all 4 app Deployments pass the `restricted` Pod Security level (server dry run); **data and monitoring pods don't yet** | Nothing |

## Activating the scaffolded points

**TLS (1):** install cert-manager, then set the ingress host to your public FQDN and
keep `cert-manager.io/cluster-issuer: letsencrypt-prod` (or `selfsigned` for the
`.local` lab). For the local lab, HTTP still works even without cert-manager — the
`tls:` secret is simply absent.

**SSO/OIDC (2):** create `oauth2-proxy-secret` with your IdP's `oauth-client-id`,
`oauth-client-secret`, `oauth-cookie-secret`, and `oidc-issuer-url`, then run
`OIDC_ENABLED=true ./k8s/deploy.sh`. This deploys oauth2-proxy, the callback ingress,
swaps the observability ingresses from basic-auth to external-auth, and flips Grafana's
native OAuth on.

**Secret manager (6):** install ESO, create the IAM/cloud credential Secret referenced
by the `ClusterSecretStore` (use IRSA/Workload Identity in production), pre-create the
remote secrets (`llama-agent/app`, `llama-agent/db`, `llama-agent/oauth2-proxy`), then
`ESO_ENABLED=true ./k8s/deploy.sh` — this skips the static `k8s/secrets.yaml` so ESO
owns the Secrets.

**Managed datastores (5):** for production HA, point `DATABASE_URL` / `REDIS_URL` at
managed Postgres (RDS / Cloud SQL) and Redis (ElastiCache / Memorystore) instead of the
in-cluster Deployments, and keep the backup CronJob as an extra safety net (or rely on
the managed service's native PITR).

**Multi-provider LLM (9):** set `LLM_PROVIDER_CHAIN=groq,openai,anthropic` and supply
the provider keys. The chain and fallback resolver are wired and tested; the actual
non-Groq client construction is the one follow-up that needs your key and a test pass.
Groq stays the instrumented, tracing-preserving default.

## Deploy flags

`./k8s/deploy.sh [env]` reads these env vars. All default **off**, so the local lab
keeps working without extra operators:

```bash
CERT_MANAGER=true ESO_ENABLED=true OIDC_ENABLED=true NETWORK_POLICY=true \
  ./k8s/deploy.sh production
```

## The legacy monitoring login

In the **local lab** the monitoring UIs are protected by a shared basic-auth login
(`admin` / the monitoring password), because no cert-manager or SSO is installed
there. That password exists only in the live Kubernetes secret and in the gitignored
`secrets/grafana_admin_password.txt` — **it has never been committed.** In cloud
deployments, TLS and SSO (points 1 and 2) replace it.

## Kubernetes deployment

Manifests live in `k8s/` and cover API, web, frontend, MCP server, PostgreSQL, Redis,
secrets, namespace and ingress.

```bash
./k8s/deploy.sh            # one-command deploy (kubectl + nginx ingress)
```

`deploy.sh` applies the namespace first, installs optional operators (cert-manager /
ESO) and waits for their CRDs, creates Secrets from `secrets/*.txt`, then rolls out
infra → app → ingress → monitoring → backups/HPA/PDB → NetworkPolicies.

> **hosts file:** add `llama-agent.local` → ingress IP. Ingress routes `/` → Next.js,
> `/api/*` → API (prefix stripped), `/ws/*` → API WebSocket; MCP stays internal.

> **Images** come from Docker Hub (`ravneet231/llama-agent*`). CI pushes `:latest`,
> `:v7` and an immutable `:<git sha>`; the CD job renders `:<sha>` into the manifests
> (`k8s/apply-app.sh`) so every deploy is one rollout (and `kubectl rollout undo`
> works).

> **Upgrading an existing cluster:** uploads moved from a PVC to the shared ChromaDB
> index, so the old `uploads-pvc` can be removed:
> `kubectl -n llama-agent delete pvc uploads-pvc`.

> **Staging vs production:** give the GitHub `staging` and `production` environments
> their own `KUBE_CONFIG` and app secrets, including a random `MCP_AUTH_TOKEN` of at
> least 32 characters. Each environment uses the same token for its API and MCP
> Deployment, but staging and production should have distinct tokens.

> ⚠️ **Port 80 clash:** the Compose stack's `nginx` service also binds host port
> 80/443, which conflicts with the Kubernetes ingress. Run **either** Compose **or**
> k8s — don't start Compose's `nginx` while the k8s ingress is up, or one will fail to
> bind the port. (The API, frontend, db and redis Compose services are fine to run
> alongside k8s; only `nginx` clashes.)

## CI/CD status

`.github/workflows/main.yml` runs: tests, lint, security scans, frontend build → RAG
retrieval gate (`--min-hit6 0.89`, 0 leaks) → build and push 3 images (`:<git sha>`)
→ deploy to staging → production.

**The deploy jobs are parked on purpose.** They run on `ubuntu-latest` — no
self-hosted runner is registered, and a job whose `runs-on` matches nothing waits in
the queue forever — with a 15-minute timeout so that can never happen silently again.
Their `✅ Check deploy is configured` gate reports "cloud deploy skipped" and skips
every kubectl step unless `ENABLE_DEPLOY` is `true` **and** `KUBE_CONFIG` and
`DOCKER_USERNAME` are set.

To deploy for real: register a self-hosted runner on the machine with the kind
cluster, flip `runs-on` back to `self-hosted`, set `ENABLE_DEPLOY=true` and those
secrets. Details in [`CI_FINDINGS.md`](CI_FINDINGS.md) finding 7.
