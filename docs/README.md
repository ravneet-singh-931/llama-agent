# Documentation map

This page is the entry point for the repository's findings, operating notes, and
reference material. Findings documents state the evidence they rely on and the
limits of that evidence; reference documents explain the current paths and
configuration without turning an old test run into a claim about today's state.

The fresh documentation inventory for this checkout found **34 Markdown files**
(31 in `docs/` including this index and the artifact register, plus 3 in
`docs/notes/`), **9 chart images**, and **22 screenshots**. The standalone
observability guide is Markdown; its unmaintainable duplicate DOCX was removed.
The tracked diagrams and image provenance are listed in
[`ARTIFACTS.md`](ARTIFACTS.md).

> Test counts and evaluation scores in the findings are historical, scoped
> measurements. Do not read them as a fresh full-suite result. This documentation
> pass did not run the full suite. The repository inventory found 80
> `tests/test_*.py` files (81 Python files total in `tests/`), 40 top-level
> `modules/*.py` files, 34 frontend `.tsx` files, and no frontend files matching
> `*.test.*` or `*.spec.*`. A filename scan is not proof that no UI behavior is
> exercised by another mechanism.
>
> Some source notes in this checkout contain dates later than this documentation
> snapshot (2026-11-10). The original text is preserved where useful, but those
> timestamps and the associated run/deployment claims were not independently
> validated in this pass. Check the relevant logs or live environment before
> treating them as a current or completed event.

## Findings and investigations

| Document | What it covers |
|---|---|
| [`AGENT_FINDINGS.md`](AGENT_FINDINGS.md) | Specialist agents, orchestration, tool use, and measured failure modes. |
| [`BUGS_FOUND.md`](BUGS_FOUND.md) | Bug register with symptoms, fixes, and the evidence recorded for each item. |
| [`CI_FINDINGS.md`](CI_FINDINGS.md) | CI behavior, skipped work, and checks whose status may be mistaken for coverage. |
| [`CODE_QUALITY.md`](CODE_QUALITY.md) | Maintainability and implementation issues, with their disposition. |
| [`COVERAGE_API.md`](COVERAGE_API.md) | API coverage investigation and the limits of branch/line evidence. Figures are snapshots, not a current coverage claim. |
| [`DARK_MODULES.md`](DARK_MODULES.md) | Module-level usage and coverage inventory; see its measurement date and denominator. |
| [`DRIFT_FINDING.md`](DRIFT_FINDING.md) | Retrospective eval drift analysis and its judge-validation and coverage caveats. |
| [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) | Evaluation design, historical failures, scoring defects, run coverage, and judge limitations. |
| [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md) | Repository-manifest and cluster checks; distinguish checked-in configuration from live deployment. |
| [`MIGRATIONS.md`](MIGRATIONS.md) | Database migration history, what was exercised, and what remains unverified. |
| [`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) | Metrics, tracing, alerting, and operational evidence limits. |
| [`RAG_FINDINGS.md`](RAG_FINDINGS.md) | Retrieval, ranking, caches, answer checks, and small-corpus measurement limits. |
| [`SECURITY_FINDINGS.md`](SECURITY_FINDINGS.md) | Security findings, fixes, open items, and the conditions under which each applies. |

## Orientation, operation, and decisions

| Document | What it covers |
|---|---|
| [`ARTIFACTS.md`](ARTIFACTS.md) | Image and generated-file inventory, source/provenance status, and diagram regeneration commands. |
| [`AUDIT_OVERVIEW.md`](AUDIT_OVERVIEW.md) | Chronological map of the audit work and the scope of its major parts. |
| [`CASE_STUDIES.md`](CASE_STUDIES.md) | Longer narratives connecting selected findings to their evidence and limitations. |
| [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md) | Kubernetes hardening manifests, optional integrations, prerequisites, and parked deployment work. |
| [`COMMANDS.md`](COMMANDS.md) | Common local, CI, evaluation, and diagnostic commands. Re-check results rather than treating examples as current runs. |
| [`E2E_JOURNEY.md`](E2E_JOURNEY.md) | One end-to-end test journey and the assumptions it exposed. |
| [`ENVIRONMENT.md`](ENVIRONMENT.md) | Environment-variable inventory and how settings are read. |
| [`FILE_MAP.md`](FILE_MAP.md) | Repository file/module map, including the frontend and test tree. |
| [`GLOSSARY.md`](GLOSSARY.md) | Project vocabulary and pointers to where concepts are implemented. |
| [`MY_ERRORS.md`](MY_ERRORS.md) | Audit mistakes, their impact, and the practices adopted afterward. |
| [`README.md`](README.md) | This index. |
| [`REQUEST_FLOW.md`](REQUEST_FLOW.md) | Request path through the API, anchored to code locations. |
| [`ROADMAP.md`](ROADMAP.md) | Current disposition of audit work and explicitly open follow-ups. |
| [`RUNNING_TESTS.md`](RUNNING_TESTS.md) | Test commands, CI selection, and historical run accounting. Collected cases are not passing cases. |
| [`SLO.md`](SLO.md) | Chat SLI/SLO definitions, windows, alert rules, and what those signals do not prove. |
| [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) | Common setup and diagnostic failures with pointers to detailed evidence. |
| [`observability-dashboard-guide.md`](observability-dashboard-guide.md) | Reading the Grafana captures and Phoenix trace examples without overclaiming from a small sample. |

## Learning and interview notes

These files are intentionally separated from findings. They are working/learning
material, not additional measurements of the running system.

| Document | What it covers |
|---|---|
| [`notes/DEFENCE_SHEET.md`](notes/DEFENCE_SHEET.md) | Interview prompts, concise answers, and a ranked set of project highlights. |
| [`notes/EVAL_POST_INVENTORY.md`](notes/EVAL_POST_INVENTORY.md) | Candidate evaluation-story material, source pointers, and corrections to check before reuse. |
| [`notes/STUDY_PLAN.md`](notes/STUDY_PLAN.md) | A guided reading and study plan for the codebase. |

## Start here by question

- **What is the current disposition of the audit?** Read [`ROADMAP.md`](ROADMAP.md),
  then [`AUDIT_OVERVIEW.md`](AUDIT_OVERVIEW.md) for chronology.
- **Can I trust a particular evaluation number?** Start with
  [`EVAL_FINDINGS.md`](EVAL_FINDINGS.md) and [`DRIFT_FINDING.md`](DRIFT_FINDING.md);
  check the run, denominator, judge status, and coverage before quoting it.
- **What runs on a document question?** Read [`REQUEST_FLOW.md`](REQUEST_FLOW.md),
  [`RAG_FINDINGS.md`](RAG_FINDINGS.md), and the two distinct RAG maps documented in
  [`ARTIFACTS.md`](ARTIFACTS.md).
- **What is deployed versus only configured?** Read
  [`CLOUD_HARDENING.md`](CLOUD_HARDENING.md) and [`KUBERNETES_CHECKS.md`](KUBERNETES_CHECKS.md);
  a manifest or workflow is not proof that a live service is configured.
- **How do I run or inspect the tests?** Use [`RUNNING_TESTS.md`](RUNNING_TESTS.md)
  and [`COMMANDS.md`](COMMANDS.md); keep collection, execution, and pass counts
  separate.
- **How do I read the observability screenshots?** Use
  [`observability-dashboard-guide.md`](observability-dashboard-guide.md) and
  [`SLO.md`](SLO.md). A source-match citation is not semantic support, and a
  point-in-time dashboard capture is not a production baseline.

## Evidence rule

For a measurement, keep the command or artifact, the denominator and time window,
and the limitation next to the claim. A collected case is not a passing case; a
judge score is not human validation; a citation that points to an available
filename/chunk is not entailment; and a configured deployment is not evidence
that it is live. If a document records an older result, preserve it as history
and label it as such rather than silently presenting it as current.

## Recounting the inventory

Run these from the repository root. The Markdown total includes this index and
all three notes files; line totals change as documentation changes.

```bash
find docs -type f -name '*.md' | sort | wc -l
find docs -type f -name '*.md' -print0 | xargs -0 wc -l | tail -1
find docs/charts -type f | wc -l
find docs/screenshots -type f | wc -l
find tests -maxdepth 1 -type f -name 'test_*.py' | wc -l
find modules -maxdepth 1 -type f -name '*.py' | wc -l
find frontend -type f -name '*.tsx' | wc -l
```
