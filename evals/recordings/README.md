# Eval recordings

The eval findings record an unbudgeted 60-case estimate of about **314,330 input
tokens** and a provider error quoting a **200,000-token daily limit** for the fast
model. The separate arithmetic estimate `5,239 × 60` is 314,340; these are not one
exact measurement. Current runs are quota- and account-dependent, and the runner
preflights selected work and applies a per-case budget.

The recording mode saves model replies and tool results to a local directory.
Replay reads that directory without provider calls, but **this repository does not
contain a sample recording bundle**—`evals/recordings/` has this README only. The
nightly workflow uploads recordings as GitHub Actions artifacts with **90-day
retention**. A fresh clone can replay a past CI run only if a user with repository
access downloads an artifact while it remains available. Otherwise, recording a
new run spends provider quota once.

```bash
# Record a deliberately selected run locally (provider usage applies).
python evals/run.py --record evals/recordings/my-run

# Replay that local bundle later (no provider calls or quota).
python evals/run.py --replay evals/recordings/my-run
```

## What it is, and what it is not

**It is** a way to exercise the grader against a previously saved set of model
replies and tool results without provider calls. The repository has no committed
recording bundle, so a clean clone cannot run a full replay unless a user downloads
a retained nightly artifact or creates a local recording. The current workflow's
unit tests cover recording mechanics; the scheduled eval records provider-backed
runs rather than replaying a committed fixture.

**It is not** a test that the agent answers well today. The answers are frozen.
That is what a live nightly run is intended to assess, and it still depends on
provider quota and availability. Replay checks the *measuring stick* against
saved responses; a live eval checks the *thing being measured* under that run's
conditions.

## What gets recorded

| Kind | Key | Why |
|---|---|---|
| Model replies | model + messages + tools + sampling | the answer itself |
| Streaming chunks | same | the streamed path is a separate code path |
| Tool results | tool name + arguments | a replay that called Tavily would spend quota and return a different answer |
| The date | in `manifest.json` | `today_str()` is in *every* system prompt; unpinned, a recording made on Tuesday misses every key on Wednesday |

## Guarantees the tests enforce

- **A replay never calls the provider.** A miss raises `RecordingMiss` instead
  of falling through to the network. A replay that quietly hits the provider
  spends quota and returns a different answer under the same name.
- **A replay never runs a real tool.** Same reason.
- **First write wins.** Re-recording the same request does not overwrite what
  is already saved, so a saved recording cannot change meaning silently.
- **`off` is a pure no-op.** The nightly's behaviour is unchanged.

## Layout

```
evals/recordings/my-run/  # illustrative local directory; not committed
  manifest.json            # run date, call counts
  llm.jsonl                 # one line per model call
  tool.jsonl                # one line per tool call
```

Each line is `{"key": "<16 hex>", "value": ...}`. Plain JSONL so a recording is
reviewable in a diff — you can see a prompt change made a key disappear.
