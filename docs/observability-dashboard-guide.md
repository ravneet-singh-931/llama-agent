# Grafana observability dashboard

*Screenshot-by-screenshot interpretation · metrics, readings, and limits*

> **12 unique Grafana captures** are followed by two Phoenix trace examples. These are point-in-time artifacts, not a production baseline. Rolling rates and histogram percentiles depend on the selected window; `increase()`-based counts can be fractional estimates. Small samples are especially unstable. A citation “valid” result checks that a filename and chunk exist in retrieved excerpts—it is not proof of semantic support. The PaaS chat p90 panels are not the separate route-specific 30-day SLOs.
>
> **Canonical source:** this Markdown file. The redundant Word export was removed because it duplicated the 12 Grafana images, omitted the Phoenix section, and had no reproducible Markdown-to-DOCX generation path.

Panel names, units, PromQL intent, and caveats were cross-checked against the repository dashboard and observability/SLO/RAG documentation.

## 01 · API health and request baseline

![Grafana API overview: scrape health, request rate, 5xx rate, chat p90, TTFT p90, Redis hit rate and endpoint traffic.](screenshots/observability/01-api-health-and-request-baseline.jpg)

**Visible reading —** The scrape target is UP. Application traffic is 0.063 requests/s (the summary query excludes /health); the 5xx panel reads 0.000 requests/s. Chat p90 is 950 ms, time to first answer text (TTFT) p90 is 450 ms, and the Redis cache hit rate is 74.4%. The endpoint breakdown includes /health, shown at about 0.233 requests/s, so it is not the same denominator as the application-only summary.

**Interpretation / caveat —** UP confirms that Prometheus scraped the configured API metrics target; it does not prove that PostgreSQL, Redis, MCP, or application workflows are healthy. The 5xx query falls back to a displayed zero when its series is absent, so verify scrape health before treating zero as reassuring. Redis hit rate is successful hits divided by successful hits plus misses; failed reads are excluded, and document-answer caches are separate. These are short-window rates, not daily totals.

## 02 · Chat latency percentiles and HTTP response codes

![Grafana time series for p50, p90 and p99 chat latency beside HTTP response-code rates.](screenshots/observability/02-chat-latency-percentiles-and-http-response-codes.jpg)

**Visible reading —** The percentile table reports last values of 750 ms (p50), 950 ms (p90), and 995 ms (p99); the displayed means are 1.86 s, 3.75 s, and 4.28 s, with maxima of 3.75 s, 4.75 s, and 4.97 s. HTTP 200 responses are about 0.288 requests/s at the last point (0.267 mean, 0.396 max); 405 and 503 are zero in this capture.

**Interpretation / caveat —** The p50-to-p99 spread shows the tail of the captured latency distribution, not a guaranteed response-time bound. This PaaS query aggregates chat routes and outcomes; it is not the route-specific, 30-day SLO calculation in docs/SLO.md, which excludes cancelled chats. An HTTP 200 records transport-level response status, not whether the streamed answer succeeded or was grounded. Low traffic makes short-window quantiles unstable.

## 03 · Specialist-agent volume and p90 latency

![Grafana charts of specialist agent calls per five minutes and p90 run latency by agent.](screenshots/observability/03-specialist-agent-volume-and-p90-latency.jpg)

**Visible reading —** The calls/5m panel shows a short burst: its maximum is 2.1 for coder, 1.3 for writer, and 1.1 for analyzer, planner, and research; all five last values are 0.0. The latency panel reports p90 values of 4.75 s for research, 4.50 s for coder, and 2.35 s for analyzer, planner, and writer.

**Interpretation / caveat —** These are per-agent specialist runs, not end-to-end chat latency. p90 is a percentile estimate, not the slowest call; with only a few calls its value can move sharply. Calls/5m uses Prometheus increase() over a rolling window, which can yield fractional estimates between scrapes. A last value of 0.0 means no estimated calls in the latest window, not that the agent is disabled.

## 04 · Specialist outcomes and chat invocations by route

![Grafana call counts by specialist outcome and chat route.](screenshots/observability/04-specialist-outcomes-and-chat-invocations-by-route.jpg)

**Visible reading —** The specialist-outcome chart has an OK burst (mean 0.5, maximum 5.3 calls/5m, last 0.0); cached, cancelled, error, and failed are 0.0 in the visible table. Chat-route maxima are 6.3 calls/5m for agent, 1.3 for general, and 1.1 for team. At the last point, general is 1.3 while agent and team are 0.0.

**Interpretation / caveat —** These are event counts over rolling five-minute windows, not percentages or instantaneous request rates; increase() can display fractional estimates. The route panel counts one /chat/stream request per route, not each specialist invocation inside an @team request. Likewise, a specialist run marked OK is not by itself proof that the overall user-facing answer succeeded. Zeroes describe the displayed range only.

## 05 · Route latency, MCP tool activity, and Redis reads

![Grafana panels for route-level chat p90, MCP outcomes and latency, and Redis cache read rates.](screenshots/observability/05-route-latency-mcp-tool-activity-and-redis-reads.jpg)

**Visible reading —** Route p90 last values are 2.35 s for agent, 950 ms for general, and 4.75 s for team; agent mean/max are 3.89/4.75 s. The MCP outcome panel shows only OK in this capture (maximum 1.3 calls/5m, last 0); team_status p90 is 245.60 ms. Redis hit and miss rates peak at 0.121 and 0.067 reads/s, respectively, and both are 0 at the last point.

**Interpretation / caveat —** The route panel excludes cancelled streams and keeps the route distinction that the preceding aggregate panel lacks. A single MCP tool call is only a smoke-test sample, not a reliable p90; absence of other outcome series is not evidence that every MCP path is healthy. Redis read outcomes cover the read-through JSON cache only, not writes or document-answer caching; consult scrape health if the panel is blank.

## 06 · Estimated LLM spend, process memory, and tokens

![Grafana panels for cumulative model spend, process resident memory, and input/output token counts.](screenshots/observability/06-estimated-llm-spend-process-memory-and-tokens.jpg)

**Visible reading —** Cumulative estimated spend ends at $0.0204 for qwen/qwen3.8-27b and $0.00219 for openai/gpt-oss-20b (about $0.0226 combined). In the selected range, input tokens reach about 13K and output about 1K. Process resident memory rises from roughly 202 MiB and ends at 210 MiB (207 MiB mean, 211 MiB max).

**Interpretation / caveat —** Spend is an estimate from configured Groq list prices, not a provider invoice, and the cumulative counter can reset when a process restarts. Token totals apply only to the selected Grafana range. The memory series is process RSS; it is not the whole container footprint. Although the dashboard description notes a nominal 512 MB free instance, this panel alone cannot establish total headroom or OOM risk.

## 07 · Document Q&A traffic and retrieval behavior

![Grafana panels for document Q&A HTTP responses, RAG retrieval outcomes, answer-cache lookups, retrieval latency, and chunks placed in context.](screenshots/observability/07-document-q-a-traffic-and-retrieval-behavior.jpg)

**Visible reading —** The selected range shows about 6.1 HTTP 200 responses and 0 HTTP 500s. Retrieval outcomes peak at 3.5 empty and 1.3 hit calls/5m. The visible memory-cache lookup series peak at about 1.3 hits and 3.5 misses per five minutes. Retrieval latency is p50 5.0 ms / p95 9.5 ms; chunks placed in answer context are p50 6.5 / p95 7.9.

**Interpretation / caveat —** An HTTP 200 is request activity, not proof of useful retrieval or a correct answer. A retrieval hit means at least one excerpt reached the answer context; it does not establish relevance. Retrieval latency excludes generation and CRAG, and percentiles from this small sample are unstable. Cache hits can bypass fresh retrieval and later verifier/citation events. increase()-based counts can be fractional estimates.

## 08 · Citation source-match share and end-to-end Q&A latency

![Grafana stat panels showing 100 percent citation source-match share and 95 millisecond document Q&A p95 latency.](screenshots/observability/08-citation-source-match-share-and-end-to-end-q-a-latency.jpg)

**Visible reading —** The source-match stat reads 100.0%; the document Q&A end-to-end p95 reads 95.00 ms. These are two separate measures: one is a citation-reference ratio, the other is full-route latency for POST /documents/ask.

**Interpretation / caveat —** A valid source match means the cited filename and chunk were present in the retrieved excerpts; it does not prove that the cited text semantically supports every claim. The stat does not show its denominator, and the companion outcome capture shows only about one valid check—far too little to treat 100% as a stable rate. The 95 ms p95 includes retrieval, generation, CRAG, and response overhead; it is not retrieval-only latency and needs enough requests to be meaningful.

## 09 · Citation checks by outcome

![Grafana time series showing valid citation-check events over the selected range.](screenshots/observability/09-citation-checks-by-outcome.jpg)

**Visible reading —** Only the valid series is visible. Its selected-range increase is 1.0 at the last point and 1.1 at the maximum—approximately one observed check, with the fractional maximum reflecting Prometheus estimation between scrapes. No invalid or unsourced series is shown in this capture.

**Interpretation / caveat —** A valid check verifies that a cited filename and chunk exist in the retrieved excerpts; it is not a semantic entailment test. The small denominator means this is diagnostic evidence about the checks that ran, not a citation-quality rate. Read alongside the source-match stat only when the Grafana time range is the same.

## 10 · RAG runtime configuration snapshot

![Grafana runtime-info stat showing simple_fallback, simple_memory, and disabled RAG feature flags.](screenshots/observability/10-rag-runtime-configuration-snapshot.jpg)

**Visible reading —** The runtime-info label reads: mode simple_fallback; vector store simple_memory; reranker none; CRAG off; hybrid off; semantic cache off; contextual off; and decompose off.

**Session note:** Screenshot #10 was captured during a PaaS boot in `simple_fallback` mode, with CRAG off. Screenshots #11 and #12 are from a separate session using OptimizedRAG with CRAG active; these are different session configurations, not a contradiction.

**Interpretation / caveat —** This is the API’s startup-selected configuration label, not a live health probe or RAG quality score. It does not establish that a vector database is reachable, that retrieval returned relevant chunks, or that the disabled features were needed for a particular answer. Use API scrape health and retrieval outcomes for operational evidence.

## 11 · CRAG verdicts: one supported decision

![Grafana selected-range CRAG verdict series with one supported result.](screenshots/observability/11-crag-verdicts-one-supported-decision.jpg)

**Visible reading —** The supported-verdict series rises from zero to one near the end of the displayed interval; the table reports last 1 and maximum 1. No other verdict series is visible.

**Interpretation / caveat —** This counts verifier decisions that actually ran; it is not a pass rate or a general answer-correctness score. Short or cached answers may skip verification, so the count is not a denominator for all document answers. One supported decision is only one sample and should not be generalized.

## 12 · CRAG verdicts beside citation-check outcomes

![Grafana side-by-side panels showing supported CRAG verdicts and valid citation checks.](screenshots/observability/12-crag-verdicts-beside-citation-check-outcomes.jpg)

**Visible reading —** The visible supported-verdict series reaches about 2 (table last/max 2). The valid citation-check series reaches about 2.1 (last/max 2.1). No unsupported/unsure verdict or invalid/unsourced citation series is visible in this screenshot.

**Interpretation / caveat —** These are separate event counters, not a paired sample proving that two answers were correct: CRAG records a verifier decision, while citation validity checks source references. Fractional increase() values are estimates, and the sample is very small. “Supported” and “valid citation” should not be presented as semantic grounding or answer accuracy.

## Phoenix trace examples

Phoenix traces show the execution path for an individual request. Grafana Screenshot 12 shows CRAG and citation-check counts aggregated over a selected time range; the two views complement one another, but are not automatically correlated trace-to-metric evidence.

### `@team` chat trace — one `/chat/stream` request

![Phoenix trace of one multi-step chat request with LLM and web-search spans](screenshots/observability/phoenix-team-chat-trace.jpg)

This 45.2-second request trace shows five `GroqLLM.chat` spans and two `tool.web_search` calls. The selected Qwen span reports 1,896 tokens; that is the count for one span, not the total for the request. Agent-run spans are instrumented and can be inspected when emitted, but this image shows the parent team request and its child activity—not an agent-by-agent latency comparison.

**Limit:** The trace root displays **Status: Unset**, while the selected LLM child span is **OK**. The root therefore does not explicitly record an end-to-end success outcome. Treat this as one example, not a latency distribution or a production guarantee.

### Document Q&A trace — one `POST /documents/ask` request

![Phoenix trace of a Document Q&A request with two LLM-call spans and collapsed input/output panels](screenshots/observability/phoenix-document-qa-trace.jpg)

This 25.4-second request shows two `GroqLLM.chat` spans with 1,816 and 1,963 tokens displayed. The selected second span is `openai/gpt-oss-20b` at 601 ms. The screenshot shows two model-call spans; their names alone do not establish which one generated the answer and which one performed verification.

**Limit:** The trace root also displays **Status: Unset**, although the selected child span is **OK**. The LLM Input/Output panels are collapsed only in the screenshot; payloads may still be stored in Phoenix. Collapsing is not redaction—use synthetic or scrubbed traces and treat trace data as sensitive.

### How the RAG trace complements Grafana Screenshot 12

The [Grafana CRAG verdicts and citation-check panel](screenshots/observability/12-crag-verdicts-beside-citation-check-outcomes.jpg) supplies the aggregate view: its selected range shows about 2 supported verdicts and 2.1 valid citation checks. Phoenix shows the path of one request; Grafana shows counts across the selected window. Read them together as execution detail plus aggregate context—not as proof that the particular trace produced the displayed counter increments. No trace ID or exemplar is shown to link the two.

**Limit:** These panels use `increase()` over a range; Prometheus extrapolation can produce fractional estimates such as 2.1, not literal fractional events. The sample is small. A `valid` citation confirms that the cited filename and chunk appeared in retrieved excerpts; it does not establish semantic support for the answer.

## Repository context and safe reuse

Panel names, units, PromQL intent, and panel-level caveats were cross-checked against [the PaaS dashboard definition](../deploy/paas/grafana-dashboard.json) (the showcase JSON copy is byte-identical in this checkout). Chat SLO semantics were checked in [SLO.md](SLO.md); RAG limits in [RAG_FINDINGS.md](RAG_FINDINGS.md); and monitoring caveats in [OBSERVABILITY_FINDINGS.md](OBSERVABILITY_FINDINGS.md).

For any performance or quality claim, state the time range and sample count, check scrape health, and compare latency with the appropriate route-specific SLO. The repository notes that no Alertmanager is deployed, so dashboard visibility is not proof that alerts are delivered or paged.

README note: the LLMOps section features Grafana screenshots #01, #06, and #07; this guide keeps the full Grafana gallery and the Phoenix trace examples.
