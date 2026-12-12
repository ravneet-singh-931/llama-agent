## Description

<!-- Provide a clear and concise description of what this PR does. -->

## Related Issue

<!-- If this PR fixes an issue, please link to it here. -->
Fixes #

## Type of Change

- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] This change requires a documentation update

## Testing

Every command below is one CI actually runs, in `.github/workflows/main.yml`.
If a box cannot be ticked, say why in the description rather than leaving it
blank - a green check that was never run is the failure mode this repository
exists to document.

- [ ] Tests pass locally: `pytest tests/ -v -m "not mcp" -p no:phoenix`
- [ ] Offline eval gate passes: `python -m evals.gate -v` (no API key, seconds)
- [ ] Eval selftest passes: `python -m evals.run --selftest` (free, no model calls)
- [ ] CI is green (it runs all of the above plus coverage, security, lint)

Nothing to run locally for these three - they are CI-only and need no local box:
coverage floor (`--cov-fail-under=85`), `bandit`, `pip-audit`, `flake8`.

## Checklist

- [ ] My code follows the style guidelines of this project
- [ ] I have performed a self-review of my code
- [ ] I have commented my code, particularly in hard-to-understand areas
- [ ] I have made corresponding changes to the documentation
- [ ] My changes generate no new warnings
- [ ] I have added tests that prove my fix is effective or that my feature works
- [ ] New and existing unit tests pass locally with my changes
