# Roadmap — evidence, dispositions, and open limits

This page maps audit work and follow-ups, not release readiness or live service
health. The 2026-11-10 documentation pass refreshed documentation and repository
inventories but did not run the full test suite, a provider-backed evaluation, a
live Kubernetes inspection, or a production/PaaS check; “documented” does not
mean freshly reproduced. Test history and the collection-only inventory are
separated in [`RUNNING_TESTS.md`](RUNNING_TESTS.md).

## Work map

| Area | Record | Disposition and evidence boundary |
|---|---|---|
| Evaluation harness | [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md), [`evals/README.md`](../evals/README.md) | The current findings file has 20 numbered entries (1–15, 17–21). Scores and run totals are historical, scoped measurements; the judge has no human-labeled validation set. |
| Agents and orchestration | [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) | Fixes and known limitations are recorded per finding. The `code-intervals` score has not been re-measured after the evaluator fix; latency and prompt-rule follow-ups remain documented. |
| Observability | [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md), [`SLO.md`](SLO.md) | Nine numbered findings describe metrics, tracing, logs, and alerting. Screenshots are snapshots; alert rules do not by themselves provide paging. |
| Retrieval / RAG | [`RAG_FINDINGS.md`](RAG_FINDINGS.md), [`ARTIFACTS.md`](ARTIFACTS.md) | R1–R6 plus ten preserved legacy rows. Retrieval numbers use a small fixed corpus; runtime paths depend on configuration and startup fallbacks. The two RAG diagrams serve different purposes/routes. |
| Security and tenant boundaries | [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) | The original four questions were expanded with later source-level findings. S9.1–S9.5 remain open in the document; S9.6 is a helper-level routing observation, not an API-path reproduction. Read each finding's scope and status rather than treating this page as a penetration-test report. |
| API / module coverage | [`COVERAGE_API.md`](COVERAGE_API.md), [`DARK_MODULES.md`](DARK_MODULES.md) | Coverage values are dated report snapshots; some later figures use existing coverage data. None is a fresh whole-suite measurement from this documentation pass. |
| Kubernetes and cloud | [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md), [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md) | Manifests and historical cluster checks are documented separately. No current cluster or cloud account was inspected; checked-in configuration is not evidence of deployment. |
| Database migrations | [`MIGRATIONS.md`](MIGRATIONS.md) | The recorded migration tests use SQLite. PostgreSQL behavior remains unverified. |
| Frontend | [`FILE_MAP.md`](FILE_MAP.md), [`COVERAGE_API.md`](COVERAGE_API.md) | The current filename inventory found no frontend files matching `*.test.*` or `*.spec.*`; that scan does not prove no UI behavior is exercised by another mechanism. |

## Open work and unverified claims

These are follow-ups, not implied failures of every running deployment. The
owning findings document has the source details and any conditions.

1. **Run current test and coverage commands.** A collection-only case count is
   not a passing count. Use [`RUNNING_TESTS.md`](RUNNING_TESTS.md), preserve the
   full output and environment, and label skips and test selection.
2. **Validate migrations against PostgreSQL.** The existing evidence is SQLite
   only; a PostgreSQL run is needed before claiming production-engine coverage.
3. **Re-measure `code-intervals` with the fixed evaluator.** Fixing the checker
   does not retroactively re-score its old 1.25 result.
4. **Keep the LLM judge limitation visible.** There is no independent
   human-labeled validation set in this repository; judge scores and flags are
   instrument readings, not ground truth.
5. **Review the open security items in S9.1–S9.5.** The recorded topics are
   proxy/client-IP trust, WebSocket Origin validation, the health probe's
   startup-captured database status and probe semantics, process-local RAG
   fallback after a remote Chroma failure, and a `Retry-After` omission on one
   API-key error response. S9.6 is explicitly not an end-to-end reproduction.
6. **Treat live infrastructure as unknown until checked.** The deploy jobs in
   `.github/workflows/main.yml` are gated by a repository variable and secrets;
   this file alone cannot establish their current GitHub settings or a successful
   rollout. Re-run the relevant checks against the target cluster before making
   deployment claims.
7. **Revisit frontend behavior tests only if scope changes.** The inventory is a
   filename-pattern scan, not a proof of behavior-test absence. The documented
   project scope currently emphasizes backend and LLMOps work.

<a id="eval-recording-artifacts"></a>

The eval runner can write a recording with `--record DIR` and replay a local
recording with `--replay DIR` without provider calls. **No recording bundle is
committed in `evals/recordings/`; the directory contains its README only.** The
nightly workflow uploads recordings as GitHub Actions artifacts with 90-day
retention. A fresh clone cannot replay a named historical run unless the
artifact is still available and downloaded. See
[`evals/recordings/README.md`](../evals/recordings/README.md) and
[`RUNNING_TESTS.md`](RUNNING_TESTS.md).

## The original security questions

<a id="initial-security-questions"></a>

### From security — the four questions, now answered

The security investigation began with four questions. Their initial wording is
preserved in the historical heading below for citation; it is **not** the current
status. Findings S1–S4 answer those questions, while later sections S5–S9 add
further findings. See [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) for the
finding-level evidence, severity, and open/closed labels.

| Initial question | Recorded answer | Limit |
|---|---|---|
| Does `/chat/stream` lack the sanitizer used by `/chat`? | Structural containment is present on both paths; the documented difference is the non-blocking detector/audit trail. | This is a source-path analysis, not a live attack simulation. |
| Can `doc_scope.py` reach another user's document? | The investigation found owner enforcement at the store query. | The conclusion is bounded by the stores and tests reviewed. |
| Does the `web_tools` SSRF guard hold? | The investigation recorded it as holding with a DNS-rebinding caveat. | Not a guarantee against all network or resolver configurations. |
| Can a citation be wrong? | Yes; source membership does not establish that text entails a claim. | Semantic entailment is not measured by the filename/chunk-membership check. |

<a id="from-security-not-yet-investigated"></a>

### From security (not yet investigated — these are questions, not findings)

This original planning heading is retained verbatim because
[`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) and the changelog cite it. It is
an archived question label, not a statement that the investigation is still
untouched. The later findings and their current disposition are in the linked
security document.

## Evaluation and recording limits

The evaluation findings describe both code fixes and flaws in the measuring
instrument. Their own counts are deliberately non-contiguous: the current
`EVAL_FINDINGS.md` has 20 numbered findings, while older session summaries use
other totals and scopes. See that file's count explanation rather than deriving
a total from the highest number.

The 60-case provider-backed run is quota- and account-dependent. Older token
figures are estimates or observations from specific runs, not a current nightly
bill or a guaranteed provider limit. The root README and evaluation documents
state their individual denominators and judge caveats; use
[`RUNNING_TESTS.md`](RUNNING_TESTS.md) for test-result accounting. Do not quote
an old suite count, evaluation score, or coverage percentage as fresh evidence.

## Next reading

- For chronology, use [`AUDIT_OVERVIEW.md`](AUDIT_OVERVIEW.md) and
  [`CHANGELOG.md`](../CHANGELOG.md); read dates and run outputs as the historical
  snapshots they are.
- For current documentation inventory, counts, and references, use
  [`README.md`](README.md) and [`FILE_MAP.md`](FILE_MAP.md).
- For operations and reproducible commands, use [`COMMANDS.md`](COMMANDS.md),
  [`RUNNING_TESTS.md`](RUNNING_TESTS.md), and [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md).
