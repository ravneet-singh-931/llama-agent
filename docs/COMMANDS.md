# Common commands and evidence boundaries

This is a command reference, not a run log. Commands that depend on a live
cluster, provider account, or Docker stack were **not** run as part of this
documentation pass. Historical output counts elsewhere in `docs/` are not
implied by these examples; see [`RUNNING_TESTS.md`](RUNNING_TESTS.md) for the
current CI test selection and the collection-versus-pass distinction.

## Everyday local commands

```bash
# Start / stop the local stack
docker compose up -d
docker compose down

# Rebuild after code changes
docker compose up -d --build api mcp-server frontend

# Logs and status
docker compose logs -f api
docker compose logs -f frontend
docker compose ps

# Python tests (the CI marker selection; no expected pass count is implied)
pytest tests/ -q -m "not mcp" -p no:phoenix
```

The GitHub Actions coverage step also downloads the reranker model, writes XML
coverage, and enforces an 85% floor. See [`RUNNING_TESTS.md`](RUNNING_TESTS.md)
for the exact CI command.

## Reproduce measurements

These commands reproduce or inspect documented measurements only when run with
the same code, dataset, dependencies, credentials, and service scope. They do
not guarantee that a previous output will recur.

```bash
# Fixed-corpus retrieval evaluation and tenant-leak gate (no LLM judge)
python -m evals.rag_eval retrieval --min-hit6 0.89

# Agent evaluation on a deliberately selected live Kubernetes pod.
# This spends provider quota; select a category and budget intentionally.
POD=$(kubectl -n llama-agent get pods -o name | grep llama-agent-api | head -1)
kubectl -n llama-agent exec "$POD" -- \
  python -m evals.run --category coding --pause 60 --out /tmp/e.json
kubectl -n llama-agent exec "$POD" -- cat /tmp/e.json > e.json

# Per-agent metrics from one pod (/metrics refuses proxied requests)
kubectl -n llama-agent exec "$POD" -- python -c \
  "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())" \
  | grep llama_agent_agent_run_seconds_count

# Chat duration by route and outcome
kubectl -n llama-agent exec "$POD" -- python -c \
  "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())" \
  | grep llama_agent_chat_seconds_count

# SLO burn-rate alert rules loaded in Prometheus
kubectl -n llama-agent exec deploy/prometheus -- \
  wget -qO- http://localhost:9090/api/v1/rules \
  | grep -o '"name":"Chat[A-Za-z]*SLOBurn"'

# Kubernetes checks (require the cluster and matching CNI/metrics services)
kubectl -n llama-agent get hpa
kubectl run np-test -n default --rm -i --restart=Never --image=busybox:1.36 -- \
  wget -qO- -T 5 http://llama-agent-api-service.llama-agent:8000/health

# Confirm Prometheus scrapes API pods individually
kubectl -n llama-agent exec deploy/prometheus -- \
  wget -qO- 'http://localhost:9090/api/v1/targets?state=active' \
  | grep -o '"scrapeUrl":"[^"]*"'
```

The live-cluster commands above are diagnostic examples. The final command that
runs `wget` from a different namespace is expected to time out only when the
NetworkPolicy is applied and the test pod is outside the allowed namespace; that
outcome is not guaranteed on an unconfigured cluster. The current live cluster
state was not inspected here.

## Recording and replaying evaluations

The code supports recording model/tool responses and replaying them without a
provider call. This checkout contains only
[`evals/recordings/README.md`](../evals/recordings/README.md), not a saved
recording bundle. A fresh `--record` run spends provider quota; replay is free
only after a recording has been created and kept.

```bash
# Record one deliberately selected run (provider usage applies)
python evals/run.py --record evals/recordings/my-run

# Replay that local bundle; does not call the provider or real tools
python evals/run.py --replay evals/recordings/my-run
```

A replay checks that the harness can consume the saved responses; it does not
prove current live-agent quality. Run it with the same dataset and grader
version if you need comparable results. The runner's budget and coverage
behavior are described in [`evals/README.md`](../evals/README.md) and
[`EVAL_FINDINGS.md`](EVAL_FINDINGS.md).

The eval findings record an unbudgeted 60-case estimate of **314,330 input
tokens** and a provider daily cap of **200,000 tokens** from a historical error
response. The content inventory also shows a derived `5,239 × 60 = 314,340`
figure. These are an observed/rounded run estimate and an arithmetic estimate,
respectively; do not collapse them into one exact measurement. The current
nightly runner applies per-case budgeting and preflights selected runs, but a
provider can still refuse calls after quota exhaustion. See
[`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) for the source record and caveats.

## Kubernetes and deployment commands

The CI deploy jobs are opt-in/parked; a green test workflow does not imply a
cluster deployment. On a machine where the intended release checkout and kind
cluster are already selected, first inspect the state and then build/push the
same verified commit:

```bash
git status --short --branch
git log -1 --oneline
TAG=$(git rev-parse HEAD)
docker build -t ravneet231/llama-agent:$TAG .
# Build/tag/push the matching MCP-server and frontend images as required.
# Stop if the retrieval gate fails:
python -m evals.rag_eval retrieval --min-hit6 0.89
docker push ravneet231/llama-agent:$TAG
bash k8s/apply-app.sh "$TAG" llama-agent
bash k8s/wait-rollout.sh llama-agent
# Roll back only after confirming the target deployment:
kubectl -n llama-agent rollout undo deploy/llama-agent-api
```

This is an example procedure, not a deployment guarantee. The documented
cluster backup/restore and NetworkPolicy checks are in
[`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md); cloud prerequisites and parked
workflow details are in [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md).
