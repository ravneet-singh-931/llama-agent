# Media and generated-artifact register

This register records the source, current in-repository references, and limits of
the documentation images and interactive diagrams. “Generated” does not mean
that a clean clone can rebuild an artifact: some outputs have a tracked source
but depend on a renderer that is not vendored here, and several screenshots have
no tracked capture recipe.

**Documentation snapshot: 2026-11-10.** Revision hashes embedded in workflow
sources and HTML metadata are preserved verbatim as provenance identifiers. This
pass did not reconcile their commit timestamps against the documentation
snapshot or regenerate the diagrams; do not treat a source hash as evidence of a
live deployment or a new event.

## Interactive diagrams

| Diagram | Tracked authoring source | Output and published route | Provenance / status |
|---|---|---|---|
| Optional hosted topology | [`hosted-topology.architecture.json`](../frontend/public/architecture/hosted-topology.architecture.json) | [`hosted-topology.html`](../frontend/public/architecture/hosted-topology.html); GitHub Pages `/diagram.html` | Archify 3.4.0 HTML. Its source links are pinned to revision `72cbc17f89ba4829120b8acf2e0498d3fad68d6a`. It describes an optional split-platform recipe, not live service health. |
| Chat stream and guardrails | [`chat-stream.workflow.json`](../.archify/chat-stream-20261110/chat-stream.workflow.json) | [`chat-stream.html`](../frontend/public/architecture/chat-stream.html); GitHub Pages `/chat-stream.html` | Archify 3.4.0 HTML. Source links are pinned to `8fc63048264b7371dff17c80c152ffc34b9c439e`. The diagram documents the checked-in flow at that revision; it is not a runtime trace. |
| RAG pipeline overview | [`rag-flow.workflow.json`](../.archify/rag-overview-20261110/rag-flow.workflow.json) | [`rag-flow.html`](rag-flow.html); GitHub Pages `/rag-flow.html` | 10 nodes / 10 edges. The workflow metadata pins source links to `a807575b37e9bfe5e9d7841febd9f73945290e16`; the `/documents/ask` source range was corrected before the recorded delivery. The former local delivery receipt (`docs/rag-flow.delivery.json`) was a workspace sidecar, not a tracked CI result, and has been deleted; no receipt result is claimed here. HTML SHA-256: `f01c8d45fc6fc6dfd76cb4312e95acdaeb930572c310f23e5314d07e3a70f2c5` (1,256,903 bytes). Showcase checks, when recorded, are automated layout/provenance checks, not a claim of human visual approval. |
| Panelized RAG walkthrough | [`ragflow.workflow.json`](../.archify/ragflow-20261110/ragflow.workflow.json), seven panel workflow inputs, and the tracked build scripts in [`.archify/ragflow-20261110/`](../.archify/ragflow-20261110/README.md) | [`ragflow.html`](../frontend/public/architecture/ragflow.html), plus seven linked panel pages; GitHub Pages `/ragflow.html` | 28 unique nodes / 53 edges across 7 panels. The source-set README records a prior `python .archify/ragflow-20261110/build-page.py --check` pass of the source/coverage contract (7/7 Showcase panels); this documentation pass did not rerun it. The README also says browser/visual inspection remains outstanding; the build check is not a substitute. The master source pins `f37af039f0938455bf8441d28d3ef6a850c9662c`. |

The Pages workflow, [`.github/workflows/publish-diagram.yml`](../.github/workflows/publish-diagram.yml), stages `/diagram.html`, `/chat-stream.html`, `/ragflow.html`, and `/rag-flow.html`. The seven-panel walkthrough is `/ragflow.html`; the overview is `/rag-flow.html`. They are separate artifacts and routes—the hyphen is significant. The staging step now checks that both output paths exist, so accidentally assigning both copies to one route fails before Pages deploys. This verifies the checked-in staging script, not that Pages has deployed the current checkout.

The narrative candidate `docs/rag-flow-story.html` and its review files under
`.archify/rag-overview-20261110/story/` remain local-only and are ignored by Git.
Their role, durable source/receipt, and publish route have not been settled, so
they are excluded from the artifact table; no clean-checkout regeneration
command is claimed. The ignored `.archify/rag-overview-20261110/review/` bundle
is local inspection output, not a tracked source or published artifact.

### Regenerating the Archify outputs

The HTML metadata identifies Archify **3.4.0**. The CLI is not vendored and is
not declared as a project dependency. It is not available in this documentation
workspace, so regeneration was **not** executed here. The commands below record
the intended `archify deliver` invocations; confirm the syntax with the matching
3.4.0 CLI before running them. They assume the repository root as the current
directory. Review source-revision metadata and source references before
regenerating a map after code changes.

```bash
archify deliver architecture \
  frontend/public/architecture/hosted-topology.architecture.json \
  frontend/public/architecture/hosted-topology.html \
  --quality showcase --repo-root .

archify deliver workflow \
  .archify/chat-stream-20261110/chat-stream.workflow.json \
  frontend/public/architecture/chat-stream.html \
  --quality showcase --repo-root .

archify deliver workflow \
  .archify/rag-overview-20261110/rag-flow.workflow.json \
  docs/rag-flow.html \
  --quality showcase --repo-root .
```

The panelized walkthrough has a repository-specific build contract. Follow the
full instructions in [`.archify/ragflow-20261110/README.md`](../.archify/ragflow-20261110/README.md):
run `build-panels.py`, run `refresh-panels.py --archify-cli /path/to/archify.mjs`
to validate and render the seven panels, then run `build-page.py`. Finish with
`python .archify/ragflow-20261110/build-page.py --check`. Do not copy one map's
HTML over the other; the hyphen in `/rag-flow.html` is significant.

Archify delivery receipts produced by local regeneration can contain absolute
workspace paths. They are audit sidecars, not portable source files; the
tracked workflow JSON and the artifact register are the durable provenance.

## Screenshots and animated previews

The **12 numbered Grafana captures** and **two Phoenix trace captures** are
referenced by [`observability-dashboard-guide.md`](observability-dashboard-guide.md).
The root README embeds Grafana captures 01, 06, and 07 and links the three
animated previews below. The captures are point-in-time examples, not a
production baseline or a representative sample.

**Editorial decision:** README showcase panel selection remains deferred.

| Files | Current reference / status |
|---|---|
| [`screenshots/observability/01-api-health-and-request-baseline.jpg`](screenshots/observability/01-api-health-and-request-baseline.jpg) through [`12-crag-verdicts-beside-citation-check-outcomes.jpg`](screenshots/observability/12-crag-verdicts-beside-citation-check-outcomes.jpg) | Twelve numbered Grafana screenshots; each is interpreted in the Markdown guide. Capture times and dashboard windows are not equivalent to an SLO period. |
| [`screenshots/observability/phoenix-team-chat-trace.jpg`](screenshots/observability/phoenix-team-chat-trace.jpg), [`screenshots/observability/phoenix-document-qa-trace.jpg`](screenshots/observability/phoenix-document-qa-trace.jpg) | Two individual Phoenix trace examples used by the guide. They are separate request traces, not trace-to-metric exemplars for Grafana's aggregate counters. Trace payloads may be sensitive. |
| [`screenshots/live-topology.gif`](screenshots/live-topology.gif) | README preview linked to `/diagram.html`; the original interactive HTML is the diagram source. The GIF's frame-capture/encoding recipe is not tracked. |
| [`screenshots/chat-stream.gif`](screenshots/chat-stream.gif) | README preview linked to `/chat-stream.html`; the original interactive HTML is the diagram source. The GIF's frame-capture/encoding recipe is not tracked. |
| [`screenshots/rag-flow.gif`](screenshots/rag-flow.gif) | README preview linked to `/rag-flow.html`; the original interactive HTML is the diagram source. The GIF's frame-capture/encoding recipe is not tracked. |
| [`screenshots/architecture-rag.png`](screenshots/architecture-rag.png) | The Pages workflow copies this file to `/screenshots/architecture-rag.png`; no current page reference to the copied image was found. Retained as a static asset. |
| [`screenshots/app-analyzer.png`](screenshots/app-analyzer.png) | Archived UI capture; not referenced by current Markdown. |
| [`screenshots/grafana-agents.png`](screenshots/grafana-agents.png), [`screenshots/grafana-llmops.png`](screenshots/grafana-llmops.png) | Archived dashboard captures; not referenced by current Markdown. The current README/guide uses the numbered observability set instead. |
| [`screenshots/phoenix-llm-span.png`](screenshots/phoenix-llm-span.png) | Archived single-span capture; not referenced by current Markdown. The current guide uses the two trace captures listed above. |

The repository contains the exported screenshot files but not a full capture
recipe for these images. The numbered guide checks its panel descriptions
against the dashboard configuration; that does not establish when or where a
live service produced each capture.

## Chart images

All nine files under `docs/charts/` are retained images. The `post01`–`post06`
files are visual exports associated with evaluation posts; most do not have a
tracked source generator. A file's presence is not independent evidence that an
external post was published.

| Image | Source / reference status |
|---|---|
| [`charts/02-five-bugs.png`](charts/02-five-bugs.png) | Static slide. No generator or source data file was found in the repository. |
| [`charts/number_trail_chart.png`](charts/number_trail_chart.png) | Referenced by [`notes/DEFENCE_SHEET.md`](notes/DEFENCE_SHEET.md). Its generator/source data is not present in the repository. |
| [`charts/post01-grid-dark.png`](charts/post01-grid-dark.png) | Regenerable with [`scripts/make_post_grid.py`](../scripts/make_post_grid.py). |
| [`charts/post01-two-denominators-dark.png`](charts/post01-two-denominators-dark.png) | Regenerable with [`scripts/make_post_chart.py`](../scripts/make_post_chart.py). |
| [`charts/post02-sample-size-dark.png`](charts/post02-sample-size-dark.png) | Regenerable with [`scripts/make_post02_slide.py`](../scripts/make_post02_slide.py); also named in [`notes/EVAL_POST_INVENTORY.md`](notes/EVAL_POST_INVENTORY.md). |
| [`charts/post03-invisible-hyphen-dark.png`](charts/post03-invisible-hyphen-dark.png) | Static slide; no generator/source data found in the repository. |
| [`charts/post04-per-call-vs-per-case-dark.png`](charts/post04-per-call-vs-per-case-dark.png) | Static slide; no generator/source data found in the repository. |
| [`charts/post05-timeout-leftovers-dark.png`](charts/post05-timeout-leftovers-dark.png) | Static slide; no generator/source data found in the repository. |
| [`charts/post06-critic-three-of-four-dark.png`](charts/post06-critic-three-of-four-dark.png) | Static slide; no generator/source data found in the repository. |

## Markdown and Word guide provenance

[`observability-dashboard-guide.md`](observability-dashboard-guide.md) is the
canonical, GitHub-renderable guide. The previously tracked
`observability-dashboard-guide.docx` was removed: it duplicated the 12 Grafana
captures but omitted the two Phoenix sections now in Markdown, and the
repository had no Markdown-to-DOCX source or regeneration command.

The comparison was checked against the DOCX stored in the parent revision:
its 12 embedded images match the numbered Grafana JPGs byte-for-byte. The DOCX
was 809,415 bytes with SHA-256
`023eff173b011f098dfac9fe7372692f17bc581fadb81d1d79f48161b80c830c`. Git
history shows the Word guide preceded the Markdown guide; later Phoenix-trace
and capture-session edits were made to Markdown only. This establishes a
content relationship, not a DOCX-generation provenance. New guide changes
should be made in Markdown; do not hand-edit or recreate the removed DOCX as a
second source of truth.
