# Kubernetes checks — recorded cluster snapshot and manifest review

This document combines source-reported cluster observations (including a
2026-10-26 kind session), source-level tests, and this pass's static manifest
inventory. No full test suite or live-cluster check was run for this
2026-11-10 documentation pass. Later-dated claims, including the 2026-11-13
review, remain source-reported and were not independently validated; nothing
here describes a currently running cluster.

A fresh filesystem inventory for this documentation pass found **30 tracked
`k8s/*.yaml` files** and **87 top-level `kind:` declarations**. This is a text
count of resource declarations; it does not parse schemas, contact an API
server, or establish deployed state. The
cluster-dependent commands below require `kubectl` and a matching environment.

The source document originally described seven checks; later it added check 8
(startup without an LLM key) and check 9 (a CI dependency mismatch). Checks 8–9
are not live-cluster observations. See the dated sections below and keep those
evidence types separate.

**The through-line in the recorded checks:** a cluster can follow its manifests
correctly while assumptions about scheduling, metrics, storage, or image identity
are wrong. A successful manifest review does not prove runtime behavior.

**The backup example:** the original report says a nightly job failed three times
because it ran at boot, 13 seconds after Postgres started and before it accepted
connections. A later recorded probe scaled Postgres to zero and observed the job
wait. These are descriptions of the reported cluster session, not freshly
reproduced results.

| Check | Before | After | Proof |
|---|---|---|---|
| Nightly Postgres backup | Last 3 jobs failed | Waits for Postgres, then dumps | Postgres scaled to 0: job waited, finished when Postgres was back |
| Restore from backup | Never tested | Restore drill passes | Restored copy has the same row counts as the live DB (6 tables) |
| Autoscaling (HPA) | `cpu: <unknown>`, could not scale | Reads CPU (`3%/70%`) | `kubectl get hpa` |
| NetworkPolicy | Not known if enforced | Enforced (no change needed) | Pod in another namespace blocked, pod in `llama-agent` allowed |
| Image versions | Chroma and Phoenix on `:latest` | Pinned by digest | `k8s/chromadb.yaml`, `k8s/phoenix.yaml` |

## 1. Backup waits for Postgres

The CronJob runs at 02:00 UTC. The PC is usually off then, so Kubernetes runs the missed job
at boot. The failed jobs started at 12:25, 07:13 and 06:28 UTC (boot times). The last one
started 13 s after the Postgres container, before Postgres accepted connections, and used up
its 2 retries within seconds. Run by hand with Postgres up, the same job worked.

Fix: `pg_isready` every 5 s, up to 5 minutes, before `pg_dump`.

Proof (the app has no database for about 30 s during this test):
```bash
kubectl -n llama-agent scale deploy/postgres --replicas=0
kubectl -n llama-agent create job backup-wait-test --from=cronjob/postgres-backup
sleep 20; kubectl -n llama-agent logs job/backup-wait-test --tail=4   # Waiting for Postgres (1/60)
kubectl -n llama-agent scale deploy/postgres --replicas=1
kubectl -n llama-agent wait --for=condition=complete job/backup-wait-test --timeout=300s
kubectl -n llama-agent delete job backup-wait-test
```
Result: "Waiting for Postgres (1/60)", "(2/60)", then complete.

## 2. Restore drill

The newest dump is restored into a throwaway Postgres pod (read-only access to the backup
volume), then row counts are compared with the live database.
```bash
kubectl -n llama-agent run restore-drill --image=postgres:15-alpine --restart=Never \
  --overrides='{"spec":{"containers":[{"name":"restore-drill","image":"postgres:15-alpine","env":[{"name":"POSTGRES_PASSWORD","value":"drill-only"}],"volumeMounts":[{"name":"b","mountPath":"/backup","readOnly":true}]}],"volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"postgres-backup-pvc","readOnly":true}}]}}'
kubectl -n llama-agent wait --for=condition=Ready pod/restore-drill --timeout=120s
kubectl -n llama-agent exec restore-drill -- sh -c 'until pg_isready -h 127.0.0.1 -U postgres; do sleep 2; done'
kubectl -n llama-agent exec restore-drill -- sh -c 'F=$(ls -1t /backup/llama_agent_*.sql.gz | head -1); gunzip -c "$F" | psql -h 127.0.0.1 -U postgres -q'
printf '%s\n' "select format('select %L as t, count(*) from %I', tablename, tablename) from pg_tables where schemaname='public' order by 1 \gexec" > /tmp/count.sql
kubectl -n llama-agent exec -i restore-drill -- psql -h 127.0.0.1 -U postgres -d llama_agent -At < /tmp/count.sql
kubectl -n llama-agent exec -i deploy/postgres -- sh -c 'psql -U "$POSTGRES_USER" -d llama_agent -At' < /tmp/count.sql
kubectl -n llama-agent delete pod restore-drill
```

| Table | Restored | Live |
|---|---|---|
| api_keys | 0 | 0 |
| conversations | 3 | 3 |
| documents | 0 | 0 |
| facts | 0 | 0 |
| messages | 160 | 160 |
| users | 1 | 1 |

## 3. Autoscaling

Both HPAs showed `cpu: <unknown>` because the cluster had no metrics-server. It is now vendored
in `k8s/metrics-server.yaml` (v0.9.0) and applied with
`kubectl apply -f k8s/metrics-server.yaml`. The HPAs now read `cpu: 3%/70%`
(`kubectl -n llama-agent get hpa`). `--kubelet-insecure-tls` is set because local kind
kubelets use self-signed certificates. Remove it on a managed cluster (EKS/GKE/AKS).
Scaling up under load has not been demonstrated yet.

## 4. NetworkPolicy is enforced

kindnet (`kindest/kindnetd:v20260528`) enforces NetworkPolicy.
```bash
# from another namespace: blocked (times out, exit 1)
kubectl run np-test -n default --rm -i --restart=Never --image=busybox:1.36 -- wget -qO- -T 5 http://llama-agent-api-service.llama-agent:8000/health
# from inside llama-agent: allowed ({"status":"healthy",...}, exit 0)
kubectl -n llama-agent run np-test-in --rm -i --restart=Never --image=busybox:1.36 -- wget -qO- -T 5 http://llama-agent-api-service:8000/health
```

## 5. Pinned images

`chromadb/chroma` and `arizephoenix/phoenix` were `:latest`, so a restart could silently pull
a new version. They are pinned to the digests that were running (Chroma server 1.0.0,
Phoenix 19.4.0). To upgrade, change the digest on purpose and test.

## 6. Application containers don't run as root (recorded v3.5.5 check)

```bash
kubectl -n llama-agent exec deploy/llama-agent-api -- id                  # uid=1000(app)
kubectl -n llama-agent exec deploy/llama-agent-frontend -- id             # uid=1001(nextjs)
kubectl -n llama-agent exec deploy/llama-agent-api -- touch /app/api.py   # Permission denied
kubectl label --dry-run=server --overwrite ns llama-agent pod-security.kubernetes.io/enforce=restricted
```

The archived server-side dry run lists the pods the `restricted` level would
reject and says the four then-present app Deployments (`api`, `mcp-server`,
`web`, `frontend`) were not among them. The `web` Deployment was the legacy
Streamlit service; it is absent from the current checked-in `k8s/` inventory.
The current tree has three app Deployments (`api`, `mcp-server`, `frontend`),
and all three manifests currently include a non-root security context. The
four-Deployment dry-run result is historical, not a current admission result.

## 7. Upload 502 was an OOMKilled API pod (v3.5.5)

| | Before (reranker batch 16) | After (batch 4) |
|---|---|---|
| API pod after document questions | 1208 - 1288 MB, never released | 481 / 627 MB max |
| Question + 65 KB .docx upload | ~1630 MB > 1536 MiB limit: OOMKilled, HTTP 502 | works, 0 restarts |
| Reranker alone, 8 questions in a row (local, offline) | 1019 MB | 354 MB |
| RAG retrieval (hit@1 / hit@3 / hit@6 / MRR) | 0.816 / 0.895 / 0.921 / 0.862 | same |

Memory per pod: `process_resident_memory_bytes{job="llama-agent-api"}` in Prometheus.

## 8. The app could not start without a key (source-level investigation)

This is an archived source-level finding, not a live-cluster observation. A
2026-11-13 source note reports the following code and results; they are retained
as historical source claims, not fresh checks.

**Pre-fix code quoted by the source note.** It shows `llama_agent1.py` ending
its key loading with

```python
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    ...
    raise SystemExit("GROQ_API_KEY not set. Add it to your environment or a .env file.")
```

The source note says this ran at **import time**, and that `api.py`'s lifespan
imported the module. It reports that uvicorn then raised `SystemExit` and exited
**before opening a socket**. The recorded consequence was not just unavailable
chat, but no server endpoints:

```
$ curl -s localhost:8000/health
curl: (7) Failed to connect
```

The source note says `/health`, `/docs`, and `/openapi.json` were all unavailable;
it reports three Compose containers exiting because API, web UI, and MCP mounted
`groq_api_key`. Those are historical observations in that note, not a current
Compose startup result.

**Why it is the first thing a new clone hits.** The key lives in `secrets/`,
which is gitignored, so a fresh clone has no `secrets/` at all. The README tells
you to create the file, and the common way to do that is `touch` / `echo` — which
leaves a file that exists and is empty. Checked directly:

```python
>>> get_secret("GROQ_API_KEY")   # file exists, contains b""
''
>>> bool(get_secret("GROQ_API_KEY"))
False
```

So "I created the secret file" and "there is no key" were the same state to the
program, and both crashed it.

**Why the source note says 828 tests did not catch it.** The note reports that
tests importing `api` set `GROQ_API_KEY` first (CI used `test_key_for_ci` and the
local suite did the same), leaving the empty-key startup path untested in that
snapshot. The 828 count and this test-environment description have not been
revalidated in this pass.

**The fix described in the source note.** It says startup was allowed without a
key: the Groq client accepted an empty key, `llama_agent1` recorded
`GROQ_API_KEY_CONFIGURED` and logged a warning, and `api.py` added
`require_api_key()` to return **503** for `/chat`, `/chat/stream`, and
`/documents/ask`. The note also says `/health` gained an `llm_key` field to
separate *up and ready* from *up and unconfigured*. Those are historical
implementation claims; no subprocess test was run for this documentation pass.

**Reported before/after results**, with no key in the environment:

| Request | Before | After |
|---|---|---|
| the process | exits before binding a port | binds and serves |
| `GET /health` | connection refused | **200**, `llm_key: missing` |
| `GET /docs` | connection refused | **200** |
| `GET /tools` | connection refused | **200** |
| `POST /chat` | connection refused | **503** + what to set and where |
| `POST /chat/stream` | connection refused | **503** |
| `POST /documents/ask` | connection refused | **503** |

The source note names `tests/test_boot_without_key.py` (5 tests), which it says
boot the app in a subprocess with the key removed; it reports that restoring the
`SystemExit` made 4 tests fail.

**The lesson in that source note:** tests that initialize the application with a
configured key do not establish that a fresh operator can start it without one.

---

## Static inventory and manifest review (documentation pass)

This pass counted 30 YAML files in `k8s/` and 87 top-level `kind:` declarations.
A fresh text inventory finds 12 top-level `Deployment` declarations and 15 `image:`
references (including a CronJob and DaemonSets). These counts are not schema
validation or live-cluster checks. A later source note reports 31 manifests
and 89 resources; those figures are separate from this pass's text inventory.

### Verified against the manifests

| Check | Claim | Verified how | Result |
|---|---|---|---|
| 1 | CronJob waits up to 5 min for Postgres | `k8s/postgres-backup-cronjob.yaml:107` — `for i in $(seq 1 60)` with `pg_isready`, `sleep 5` | ✅ present |
| 3 | HPA on the api | `k8s/api-hpa.yaml` | ✅ `llama-agent-api-hpa`, min 2 / max 10, CPU 70%, scale-down stabilised 300 s |
| 3 | HPA on the mcp server | same file | ✅ `llama-agent-mcp-hpa`, min 1 / max 4, CPU 70% |
| 4 | NetworkPolicy includes a default deny | `k8s/networkpolicy.yaml` | ✅ `default-deny-ingress` **and** `default-deny-egress`, both `podSelector: {}` |
| 4 | Only specific pods accept ingress | same | ✅ `allow-from-ingress-nginx` scoped to 7 components |
| 5 | Chroma and Phoenix pinned by digest | Current text inventory: 15 `image:` references across deployments, DaemonSets, and a CronJob | Two references (Chroma and Phoenix) use digests; the other 13 are tag-based. Tags may be mutable; no registry state was checked. |
| 6 | Four app Deployments were non-root in the archived review | the historical audit; current `k8s/` tree has api, mcp-server, and frontend only | The old `web` entry was Streamlit and has since been removed; all three current app manifests set `runAsNonRoot: true` |
| 6 | Grafana, Loki, Prometheus run as root | current manifest text | Their container security contexts set `runAsUser: 0`; no current cluster state is inferred |

### The old four-app count included a removed service

The earlier check described four app Deployments: `api`, `mcp-server`, `web`, and
`frontend`. The `web` entry was the Streamlit service, removed from the current
repository; the checked-in tree now contains three application Deployments. The
current manifests set `runAsNonRoot: true` for those three and also for the
metrics-server and node-exporter workloads. Other data/monitoring workloads have
root or unspecified user settings. This is a source-text inventory only, not a
Pod Security admission test against a live API server.

### The sentence that exceeded the evidence

`## Still open` used to say:

> *"the backups are on the same disk as the database (losing the disk loses both)."*

**The checked-in manifests do not establish which physical disk backs either PVC.** They
declare separate claims, and `k8s/postgres-backup-cronjob.yaml:157` includes this design
comment:

> `# Separate from postgres-pvc so a disk failure on data volume doesn't also destroy backups.`

The checked-in manifests declare two separate claims: `postgres-pvc` (5Gi) and
`postgres-backup-pvc` (10Gi), both `ReadWriteOnce`; the CronJob comment says the
backup is separate from the data PVC. That establishes logical volume separation,
not physical disks or failure domains. The repository has no `StorageClass`
manifest, so the YAML alone cannot show where either claim's storage lives.

A later source note describes the lab as a one-node Docker Desktop cluster with
local storage; the checked-in tree does not establish that topology or the resulting
failure mode. **If** both claims were backed by storage on that same node,
losing its disk could affect both; `ReadWriteOnce` also constrains attachment, but
by itself does not prove a particular storage implementation. The safe conclusion
from the checked-in tree is narrower: separate PVCs are declared, while current
storage durability and failure domains are unknown.

### Cluster-dependent evidence

Backup outcome, HPA readings, cross-namespace NetworkPolicy behavior, and memory
numbers require a running cluster. Treat the saved outputs above as historical
reports, not current status; YAML text or file counts do not substitute for
runtime checks.

## Still open in the checked-in configuration or evidence

- The Grafana, Loki, and Prometheus manifests set `runAsUser: 0`.
- The repo contains no `StorageClass` manifest, and the database and backup PVCs request
  `ReadWriteOnce`. The source note describes the earlier lab as a one-node cluster; a
  current cluster's storage behavior is unknown.
- The HPA manifests target the API and MCP Deployments. Postgres, Redis, and Chroma are
  configured as single-replica services in the repository.
- The fresh text inventory found 15 `image:` references: two digest-pinned (Chroma and
  Phoenix) and 13 tag-based. A tag may move; no registry state was checked.
- The deploy-script flags for cert-manager, External Secrets, OIDC, and NetworkPolicy
  default off. Whether any are currently installed or enabled in a live environment is
  unknown.

---

## Check 9 — the integration job did not install what the image installs

*(This check concerns CI configuration, not a cluster. The checked-in workflow now installs
`requirements.txt` in both test and integration jobs; the historical mismatch described
below is not the current YAML. No current CI run result is asserted.)*

An earlier version of `.github/workflows/main.yml` installed dependencies two different ways.

| Job | Installed | Could it verify the shipped image? |
|---|---|---|
| `test` (L38) | `pip install -r requirements.txt` — pinned `mcp==1.30.0` | yes |
| `integration` (L275) | five hand-written `pip install` lines, **unpinned** | **no** |

The `test` job even carries the comment *"Pinned: install exactly what the Docker image
ships (requirements.txt)"*. The `integration` job — whose entire purpose is "every module
imports" — built its own dependency set:

```yaml
pip install groq llama-index-core llama-index-llms-groq
pip install chromadb pydantic fastapi uvicorn PyJWT bcrypt
pip install python-dotenv pypdf python-docx pandas
pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp-proto-http
pip install pytest sqlalchemy psycopg2-binary asyncpg redis "mcp<2" prometheus-client "fastmcp<4"
```

`"mcp<2"` resolves to the newest `mcp` under 2 — not the 1.30.0 the image pins. The job
could stay green while the image broke, and the one thing it was written to prove was
that the image's imports work.

### The second half: it installed a package the project explicitly excludes

The last line installed `"fastmcp<4"`. Nothing imports `fastmcp`. The MCP server uses
`from mcp.server.fastmcp import FastMCP` — a submodule of `mcp` itself, not the separate
`fastmcp` distribution. `tests/test_version_and_deps.py`
still asserts the package is absent from `requirements.txt`:

```python
def test_unused_fastmcp_is_not_in_requirements():
    assert not re.search(r"(?im)^fastmcp\b", _read("requirements.txt"))
```

So the CI job and the test suite disagreed about the dependency set, and only the suite
was right.

### The fix

```yaml
- name: "📦 Install dependencies"
  run: |
    # Pinned: install exactly what the Docker image ships (requirements.txt).
    # This job used to hand-list unpinned packages, so it could go green while
    # testing a newer `mcp` than the image actually installs. It also installed
    # the standalone `fastmcp` package, which nothing imports — the MCP server
    # uses `mcp.server.fastmcp`, which ships inside `mcp` itself.
    pip install -r requirements.txt
```

Verified that `mcp==1.30.0` alone provides `mcp.server.fastmcp`:

```
$ python -c "from mcp.server.fastmcp import FastMCP; print('ok')"
ok
```

### Why this is check 9 and not a footnote

Checks 1–8 preserve a mix of historical cluster reports and a later source-level
startup investigation; they are not one kind of evidence. Check 9 is a separate
CI-configuration finding: the historical integration job described itself as
verifying the image while installing a different dependency set. The current
workflow is not that YAML, and no current CI run is asserted here. **A green
check that does not test the thing it is named after is worse than a missing
check**, because a missing check is visible in the list.
