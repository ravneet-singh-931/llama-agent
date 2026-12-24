# Running the tests

This guide separates the command CI is configured to run from historical output
counts. **No full test suite was run during this documentation pass.** On
2026-11-10, this pass ran `.venv/bin/pytest tests/ --collect-only -q`; it exited
0 and reported **1,398 tests collected**. That was a discovery-only run: no test cases were
executed, so it is not a passing-test count. The checked-in `.coverage` file, if
present, may be stale and is not fresh coverage evidence.

The CI command below is copied from
[`.github/workflows/main.yml`](../.github/workflows/main.yml). A workflow
configuration establishes what CI is asked to run; it is not itself a green
run.

## CI command and local equivalent

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pytest pytest-cov pytest-asyncio

# Optional, but needed to mirror CI's real-ONNX reranker test:
python scripts/download_reranker.py /tmp/reranker-model
RERANKER_TEST_MODEL_DIR=/tmp/reranker-model \
  pytest tests/ -v -m "not mcp" --tb=short -p no:phoenix \
    --cov=. --cov-report=xml --cov-report=term --cov-fail-under=85
```

CI downloads the pinned reranker model and sets `RERANKER_TEST_MODEL_DIR` before
running the command. A local run without that model can skip a model-dependent
test, so its result is not directly comparable to CI. The `mcp` marker excludes
tests that start an MCP subprocess; those need a separate, intentional run.

### What the flags do

| Flag | Purpose |
|---|---|
| `-m "not mcp"` | Deselects tests marked `mcp`; those require a server subprocess. |
| `-p no:phoenix` | Prevents pytest from auto-loading the Phoenix plugin. App startup installs a process-global OpenTelemetry provider, which can interfere with later tests that need an in-memory provider. |
| `--cov=.` | Measures the whole repository, rather than only `modules/` and `api.py`. Coverage numbers from different scopes are not comparable. |
| `--cov-fail-under=85` | Enforces the configured CI floor. It is a gate, not a claim that the current run achieved any particular percentage. |
| `--cov-report=xml --cov-report=term` | Writes the XML report and prints the terminal report. |

A focused test is usually better while iterating:

```bash
pytest tests/test_auth_routes.py -q
```

To inspect the current test inventory without executing it:

```bash
pytest tests/ --collect-only -q
find tests -maxdepth 1 -type f -name 'test_*.py' | wc -l
```

The first command reports collected cases; the second counts files. Neither is a
pass count.

## Historical result claims

Older documents preserve different run snapshots: `AUDIT_OVERVIEW.md` and
`COVERAGE_API.md` record **1,267 passed / 6 skipped / 0 xfailed**; an older
`RUNNING_TESTS.md`/`COMMANDS.md` note claimed **1,300 passed / 7 skipped**; and
`DARK_MODULES.md` records **1,390 passed / 8 skipped / 89.10% coverage**. These
source-recorded claims are not a fresh, same-revision comparison; their run logs
were not revalidated here, and some embedded dates are later than this snapshot.
The old `1,267 + 34` explanation does not by itself establish a total or a pass
count: it mixes historical counts and skip accounting without raw output from one
run. They are retained in their source documents as history, not as expected
output for the command above.

For a current result, run the command at the current checkout and preserve the
full output, Python/dependency versions, test selection, model availability, and
coverage scope. A collection-only total, a stale `.coverage` database, or a CI
gate definition cannot substitute for that evidence.

## Test-suite traps

**Use the app fixture for database-backed endpoints.** Most integration tests
use `journey` from `tests/conftest.py`. It starts the app with a temporary data
directory, fake LLM, in-memory SQLite, and no external network. Calling a
DB-backed endpoint without the fixture can fail with a database-unavailable
response; that is not necessarily a product regression.

**Global brute-force and rate-limit state can leak between tests.** A test that
trips the login lockout may affect later tests in the same process. Snapshot and
restore the relevant state or use the fixture that resets it. The brute-force
keys include both the client IP and the login identifier.

**Registration sets cookies.** Clear a test client's cookies before asserting
that a prior cookie was removed; otherwise the assertion may observe a cookie
from setup.

**`TestClient` re-raises server exceptions by default.** For a route test that
needs to inspect an HTTP 500 response, construct the client with
`raise_server_exceptions=False`.

**Bound WebSocket reads.** A blocking `receive_text()` can wait indefinitely if
the server never responds. Use a bounded wait and close the connection in a
`finally` block.

**Coverage is not a semantic oracle.** Coverage can count executed lines; it
does not prove the assertion would fail for the wrong behavior. The findings
in [`COVERAGE_API.md`](COVERAGE_API.md) and
[`CI_FINDINGS.md`](CI_FINDINGS.md) record cases where tests or coverage reports
were misleading. Use focused assertions and verify the specific behavior, not
only a percentage.

## Before submitting a change

```bash
flake8 . --max-line-length=120
python -m pytest tests/ -q -m "not mcp" -p no:phoenix
```

Also run the relevant frontend checks and any subsystem-specific gates described
in the workflow. Do not report tests as passing unless they were executed in
the current checkout, and state the selected test set and any skips.
