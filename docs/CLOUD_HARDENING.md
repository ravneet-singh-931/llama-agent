# Cloud hardening — ten repository-level controls and their limits

This is an inventory of checked-in manifests, application code, Dockerfiles, and
workflow configuration—not a claim that a cloud account or Kubernetes cluster is
currently hardened. The ten points span `k8s/`, `.github/workflows/`, the app, and
container builds; they are **not all Kubernetes manifests**. No live Render,
cloud-account, or Kubernetes state was inspected during this documentation pass.

**"Scaffold"** means the repository contains a conditional integration that still
needs an operator, credentials, or an external service. Nothing is provisioned
for you, and no real certificates or keys are issued by this repository. The
status column describes repository artifacts or a dated check only; it does not
mean the feature is active in a deployment.

Only some options are enabled by default in the local lab—cert-manager, ESO,
OIDC, and NetworkPolicy are opt-in. CI does not schema-validate every Kubernetes
manifest, so a green code workflow would not prove that a future cluster accepts
them.

| # | Hardening point | What's in the repo | Repository evidence / state | External dependency or limit |
|---|---|---|---|---|
| 1 | **TLS / HTTPS** | `k8s/cert-manager.yaml` (Let's Encrypt staging/prod + self-signed issuers); ingress `tls:` blocks and issuer annotations | Configuration present; not evidence that certificates were issued or an ingress is live | Public FQDN for Let's Encrypt; install cert-manager (`CERT_MANAGER=true`) |
| 2 | **SSO / OIDC** | `k8s/oauth2-proxy.yaml` + `oauth2-proxy-ingress.yaml`; optional Grafana native OAuth env | Conditional scaffold; disabled unless configured | OIDC client ID/secret/issuer → `oauth2-proxy-secret`; enable `OIDC_ENABLED=true` |
| 3 | **Rate-limit / WAF** | `limit-rps`/`limit-rpm`/`limit-connections` + ModSecurity/OWASP CRS annotations on ingresses | Annotations are checked in; enforcement depends on the controller | ingress-nginx controller built with ModSecurity enabled |
| 4 | **Use commit-labelled app images** | CI defines `:<git sha>` tags; `k8s/apply-app.sh` renders a supplied tag into app Deployments | Build/deploy configuration only. A SHA-shaped tag is not registry-enforced immutable; no image push or pull was verified here. | Run the gated deploy; for stronger identity pin the resulting digest and enforce registry tag protections |
| 5 | **Datastore resilience + backups** | `k8s/postgres-backup-cronjob.yaml` (daily `pg_dump` → PVC); PDBs for api/postgres/redis/chromadb/mcp | Backup/PDB manifests are present; they do not provide managed database HA or prove a current backup/restore | For HA, use managed Postgres/Redis (see below); validate backup storage and restore in the target environment |
| 6 | **Secret manager** | `k8s/external-secrets.yaml` (ESO `ClusterSecretStore` + `ExternalSecret`s for AWS SM; GCP alternative commented) | Conditional scaffold | Cloud secret-manager backend + credentials; enable `ESO_ENABLED=true` |
| 7 | **HPA / PDB / quotas / NetworkPolicies** | `k8s/api-hpa.yaml`, `k8s/poddisruptionbudgets.yaml`, `k8s/resourcequota.yaml`, `k8s/networkpolicy.yaml` | Manifests are present; NetworkPolicy is opt-in and HPA needs metrics-server | Install metrics-server; enable `NETWORK_POLICY=true` to enforce NetworkPolicies |
| 8 | **CI → cloud deploy** | `.github/workflows/main.yml` deploy jobs require `vars.ENABLE_DEPLOY == 'true'` on `main`; deployment steps also require secrets | Gated in checked-in workflow; GitHub variable/secret settings and live deploy status were not inspected | Configure the repository variable and environment secrets; provide a reachable cluster/runner |
| 9 | **Paid / multi-provider LLM** | `modules/model_tiers.py` provider-chain resolution; `LLMConfig.provider_chain`; offline tests | Configuration and fallback selection are present; external provider calls were not verified here | Provider credentials; set `LLM_PROVIDER_CHAIN`; test client construction against chosen providers |
| 10 | **Non-root application containers** | Dockerfile `USER 1000:1000`; `securityContext` in the current API, MCP server, and frontend Deployments | These three current app manifests set non-root, no privilege escalation, dropped capabilities, and `RuntimeDefault` seccomp. An older dry-run note counted a fourth `web` Deployment (the removed Streamlit service); its four-of-four result is historical. Data/monitoring pods do not all use the same profile. | Re-run against the target cluster/admission version; review data and monitoring pods separately |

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

The checked-in Prometheus, Loki, and Phoenix ingress configurations use NGINX
basic auth backed by `monitoring-auth`; Grafana has its own login. The deploy
script creates the basic-auth Secret from the operator-supplied
`secrets/grafana_admin_password.txt`, and optional OIDC can replace ingress
basic auth for the monitored UIs. This describes the repository recipe, not a
currently running cluster or a verified secret value. Use a strong secret and
configure OIDC/SSO for the intended deployment; TLS alone does not replace
authentication.

## Kubernetes deployment

Manifests live in `k8s/` and cover the current API, MCP server, and frontend
Deployments, PostgreSQL, Redis, Chroma, monitoring, secrets, namespace, and ingress.
The legacy Streamlit `web` Deployment is not in the current manifest inventory.

```bash
./k8s/deploy.sh            # one-command deploy (kubectl + nginx ingress)
```

`deploy.sh` applies the namespace first, installs optional operators (cert-manager /
ESO) and waits for their CRDs, creates Secrets from `secrets/*.txt`, then rolls out
infra → app → ingress → monitoring → backups/HPA/PDB → NetworkPolicies.

> **hosts file:** add `llama-agent.local` → ingress IP. Ingress routes `/` → Next.js,
> `/api/*` → API (prefix stripped), `/ws/*` → API WebSocket; MCP stays internal.

> **Image tags** in the workflow include `:latest`, `:v7`, and `:<git sha>` for the
> app images. Pushes depend on Docker Hub credentials. The deploy script renders the
> selected commit tag into the manifests (`k8s/apply-app.sh`), but the repository does
> not enforce registry immutability for that tag; capture and pin the pushed digest if
> immutable identity is required. The workflow configuration is not evidence of a
> successful push or rollout.

> **Legacy uploads PVC:** `k8s/deploy.sh` reports an existing `uploads-pvc` as
> unused and prints a delete command. That is a repository-level migration note, not
> a check of any live volume. Before deleting a PVC, verify its contents, confirm no
> workload still uses it, and retain any data needed for recovery.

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

`.github/workflows/main.yml` defines tests, lint, security scans, a frontend build,
a RAG retrieval gate, image publishing, and conditional staging/production deploy
jobs. The checked-in YAML gates deploy jobs on
`vars.ENABLE_DEPLOY == 'true'` and `refs/heads/main`; later steps also require
`KUBE_CONFIG`, `DOCKER_USERNAME`, and runtime secrets. This repository inspection
does not reveal the current GitHub variable/secret settings, whether a self-hosted
runner exists, or whether any deployment succeeded. A configured workflow is not
deployment evidence.

To deploy for real, configure the required repository/environment settings and
credentials, ensure the runner can reach the intended cluster, and verify the
resulting rollout. The historical decision to park CI deploys is recorded in
[`CI_FINDINGS.md`](CI_FINDINGS.md) finding 7; check the workflow and GitHub
settings before reusing these instructions.
