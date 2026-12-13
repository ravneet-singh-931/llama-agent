# Common commands, and how to check the claims yourself

**Moved out of the README, 2026-12-13.** Two lists: the everyday commands, and the
ones that reproduce a specific number quoted in these documents.

Every command below was run, and the output quoted beside it is what it printed.

## Everyday

```bash
# Start / stop
docker compose up -d
docker compose down

# Rebuild after code changes
docker compose up -d --build api web frontend

# Logs
docker compose logs -f api
docker compose logs -f frontend

# Status
docker compose ps

# Run tests
pytest tests/ -q -m "not mcp"
```

## Check it yourself

These reproduce the numbers the README quotes. The first two need no API key.

```bash
# Unit/integration tests (LLM stubbed)
pytest tests/ -q -m "not mcp"            # 1300 passed, 7 skipped

# RAG retrieval + leak check (no LLM; same gate as CI)
python -m evals.rag_eval retrieval --min-hit6 0.89

# Agent eval in the cluster (pin one pod; the report stays in that pod's /tmp)
POD=$(kubectl -n llama-agent get pods -o name | grep llama-agent-api | head -1)
kubectl -n llama-agent exec $POD -- python -m evals.run --category coding --pause 60 --out /tmp/e.json
kubectl -n llama-agent exec $POD -- cat /tmp/e.json > e.json

# Per-agent metrics straight from a pod (/metrics refuses proxied requests)
kubectl -n llama-agent exec $POD -- python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())" | grep llama_agent_agent_run_seconds_count

# Chat answer time per route and outcome (the SLO metric)
kubectl -n llama-agent exec $POD -- python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())" | grep llama_agent_chat_seconds_count

# SLO burn-rate alerts loaded in Prometheus
kubectl -n llama-agent exec deploy/prometheus -- wget -qO- http://localhost:9090/api/v1/rules | grep -o '"name":"Chat[A-Za-z]*SLOBurn"'

# Kubernetes checks: backup wait, restore drill, HPA, NetworkPolicy (docs/KUBERNETES_CHECKS.md)
kubectl -n llama-agent get hpa    # cpu: N%/70%, not <unknown>
kubectl run np-test -n default --rm -i --restart=Never --image=busybox:1.36 -- wget -qO- -T 5 http://llama-agent-api-service.llama-agent:8000/health   # times out: blocked

# Prometheus scrapes each API pod, not the Service
kubectl -n llama-agent exec deploy/prometheus -- wget -qO- 'http://localhost:9090/api/v1/targets?state=active' | grep -o '"scrapeUrl":"[^"]*"'
```

## Reproducing the eval without spending quota

A full 60-case run needs ~314,330 input tokens against a 200,000/day limit, so it
cannot be reproduced from scratch at all. Every model reply and tool result is
recorded once, and a replay serves them in seconds for zero tokens:

```bash
python evals/run.py --record evals/recordings/2026-11-12-full   # once, spends quota
python evals/run.py --replay evals/recordings/2026-11-12-full   # free, no API key needed
```

A replay never calls the provider and never runs a real tool. **It proves the grading
is deterministic, not that the agent answers well today** — that is the nightly's job.
See [`evals/recordings/README.md`](../evals/recordings/README.md).

## Deploying by hand

The CI deploy jobs are parked (see [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md)). On a
machine with the kind cluster running:

```bash
git checkout main && git pull && TAG=$(git rev-parse HEAD)
docker build -t ravneet231/llama-agent:$TAG .            # + mcp-server and frontend images
# gate: python -m evals.rag_eval retrieval --min-hit6 0.89   (stop if it fails)
docker push ravneet231/llama-agent:$TAG                  # all 3 images
bash k8s/apply-app.sh $TAG llama-agent && bash k8s/wait-rollout.sh llama-agent
# rollback: kubectl -n llama-agent rollout undo deploy/llama-agent-api
```

Earlier versions (v3.4.8 – v3.5.2) were deployed this way because Actions was not
running for the account at the time. The steps are unchanged.

## Running the tests: why each flag exists

[`RUNNING_TESTS.md`](RUNNING_TESTS.md) explains `-m "not mcp"`, the coverage gate,
and the traps that cost real time.
