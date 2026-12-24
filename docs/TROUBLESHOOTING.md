# Troubleshooting

**Evidence boundary: documentation snapshot 2026-11-10.** The source note says
this material moved from the README on 2026-12-13, after this snapshot. The
troubleshooting incidents are source-reported examples, not independently
validated during this pass; use the checks below as diagnostic suggestions and
confirm each against the current logs/configuration.

## App won't start

```bash
docker info                      # is the daemon running?
docker compose ps                # which services are up?
docker compose logs api          # what failed?
```

**The most common cause is a missing secret file.** `docker compose` mounts
`secrets/*.txt` into `/run/secrets/`; if the file is absent the container starts and
then exits. `docker compose logs api` says which one. The separate MCP service also
needs `secrets/mcp_auth_token.txt`; generate a strong random value and keep it mounted
for both the API and MCP containers. A production MCP server intentionally refuses
to start without the shared token or with fewer than 32 characters.

## Groq API key error

```bash
# Key file must exist (gitignored, so clones need it)
ls secrets/groq_api_key.txt
# Rebuild the container after adding it
docker compose up -d --build api
```

**Adding the file is not enough on its own** — the mount is created at container
start, so an already-running container will not see it.

## Phoenix not showing traces

```bash
docker compose ps phoenix        # is it running?
# (Owner override only) is the port exposed?
curl http://localhost:6006/health
# Check the API can reach it
docker compose logs api | grep -i phoenix
```

**Two separate failures look identical here.** A trace that is recorded but never
exported and a trace that is never recorded both show as "nothing in Phoenix". The
API log distinguishes them: `phoenix` lines mean the exporter is running; silence
plus a working `/health` means spans are not being created. The instrumentation bug
that produced the second case is recorded in
[`OBSERVABILITY_FINDINGS.md`](OBSERVABILITY_FINDINGS.md) — a middleware that
returned no error and produced zero spans.

## Database connection failed

```bash
docker compose ps postgres redis
docker compose logs postgres
```

**The password is the usual cause, and it is deliberately not in `DATABASE_URL`.**
`modules/secrets.py` injects `POSTGRES_PASSWORD` into the URL at startup so the app
cannot drift from the password the server was initialised with. If the secret file
changed after the Postgres volume was created, the two disagree and every query
fails with an authentication error.

To reset it, delete the volume — **this destroys the data**:

```bash
docker compose down -v      # removes postgres_data
docker compose up -d
```

## Migrations did not run

If the log contains:

```
⚠️  Migrations unavailable (...); used create_all instead.
```

then Alembic could not reach `migrations/`. Until 2026-12-13 this happened in **every
built image**, because `.dockerignore` excluded the directory while `alembic.ini` was
copied in — so `init_db()` fell back to `create_all` and printed that line. It is
fixed, and `tests/test_dockerignore.py` now fails if the ignore rules exclude any path
Alembic needs. See [`MIGRATIONS.md`](MIGRATIONS.md).

## Where else to look

| Symptom | Document |
|---|---|
| A test passes but checks nothing | [`MY_ERRORS.md`](MY_ERRORS.md) — that mistake is in there |
| CI is green but did nothing | [`CI_FINDINGS.md`](CI_FINDINGS.md) |
| A number in these docs looks wrong | [`docs/README.md`](README.md) — start at the counts table |
| Nightly went red | [`DRIFT_FINDING.md`](DRIFT_FINDING.md) |
