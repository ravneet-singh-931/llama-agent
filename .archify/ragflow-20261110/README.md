# Document RAG workflow · complete panelized topology

`ragflow.workflow.json` is the authoritative, source-audited 28-node / 53-edge
workflow. The seven Archify panel sources under `panels/` copy the master node
and edge objects unchanged. The edge-ID partition and five source-audit cards
are exact-once; nodes may repeat across panels at boundaries. The master
`mainPath` and ordered `phases` stay intact in the authoritative workflow,
manifest, receipt, and page guide; they are not forced into panel-level layout
solvers because that can make otherwise readable Showcase layouts fail.
`build-panels.py --check` and `build-page.py` enforce the source and coverage
contract before writing the public page.

## Why this is seven panels

The underlying undirected master graph contains a subdivision of `K3,3`, so a
single flat drawing cannot avoid every edge crossing. The six branch vertices
are `{answer_context, citation_check, request_error}` and
`{prometheus, groq_answer, reply}`. One set of internally disjoint paths is:

- `answer_context` → `prometheus` (`retrieval-telemetry`)
- `answer_context` → `groq_answer` (`context-to-groq`)
- `answer_context` → `reply` (`context-empty`, then `empty-to-reply`, via `empty_path`)
- `citation_check` → `prometheus` (`citation-telemetry`)
- `citation_check` → `groq_answer` (`no-crag-citation`)
- `citation_check` → `reply` (`verified-citation-reply`)
- `request_error` → `prometheus` via `index-write-error`, `optimized-upsert-local`,
  `local-vector-results`, `hybrid-to-cross-encoder`, `retry-optimized`,
  `crag-retry`, and `crag-telemetry`
- `request_error` → `groq_answer` (`model-error`)
- `request_error` → `reply` (`error-to-caller`)

Archify Showcase rejects proper crossings. Coordinated panels preserve all
relationships while allowing every panel to pass that composition gate; a
single-canvas retry cannot satisfy both constraints.

## Panel coverage and latest results

| View | Nodes | Relationships | Notes | Showcase |
|---|---:|---:|---:|---|
| Request & ingestion | 11 | 10 | 0 | pass |
| Runtime selection | 5 | 5 | 1 | pass |
| Index writes & vector stores | 4 | 4 | 1 | pass |
| Retrieval & ranking | 6 | 8 | 1 | pass |
| Answer & verification | 11 | 14 | 1 | pass |
| Failure outcomes | 5 | 4 | 0 | pass |
| Telemetry & persistence | 11 | 8 | 1 | pass |
| **Union** | **28 unique** | **53 exactly once** | **5 exactly once** | **7/7 pass** |

The per-panel `*.validate.json` files are Archify readable-v2 Showcase layout
receipts. The `*.check.json` files record the rendered HTML composition checks.
`panelized-receipt.json` fingerprints the master, HTML panels, and exact
coverage. The wrapper is `frontend/public/architecture/ragflow.html`; standalone
Archify workflow pages are under `frontend/public/architecture/ragflow/panels/`.

## Rebuild

1. Run `python .archify/ragflow-20261110/build-panels.py`.
2. Run `python .archify/ragflow-20261110/refresh-panels.py`. It validates all
   sources first, rerenders all seven HTML artifacts at Showcase quality, then
   refreshes their Archify `check` receipts. If Archify is installed elsewhere,
   set `ARCHIFY_CLI=/path/to/archify.mjs`.
3. Run `python .archify/ragflow-20261110/build-page.py`. It refuses to write
   `/ragflow.html` unless validation receipts match the current panel source
   hashes, artifact-check receipts match current HTML hashes, every panel passes
   Showcase, and the node/edge/card/source-semantics audits all match.

Browser/visual inspection is still outstanding because this environment has no
Chrome/Chromium executable. The Pages workflow publishes the wrapper and all
seven linked panel assets from `main` at
`https://ravneet-singh-931.github.io/llama-agent/ragflow.html`.
