# THE ANNOTATED EVAL CODE — start here

Every file in the eval area, commented, jargon explained for a beginner Python
programmer.

**Nothing here is the real code.** These are annotated *copies* that live in
`docs/`. The real `evals/` and `tests/` files are untouched, because the
nightly eval runs off them. Learning material must never be able to break the
build.

**Line numbers are preserved.** Every block shows the line numbers from the real
file, so `run.py:707` here is the same line as `run.py:707` on your machine.

---

## Read in this order

| # | File | Lines | Annotated in | Why here |
|---|---|---|---|---|
| 1 | `evals/judge.py` | 142 | `01_judge.md` | Smallest. Shows every pattern you need |
| 2 | `evals/gate.py` | 244 | `02_gate.md` | The "free" gate. Good second file |
| 3 | `evals/checks.py` | 648 | `03_checks.md` | The graders |
| 4 | `evals/run.py` | 1536 | `04_run.md` | The engine. **Split into 5 parts** |
| 5 | `evals/rag_eval.py` | 488 | `05_rag_eval.md` | Second system |
| 6 | `evals/dataset.jsonl` | 60 | `06_dataset.md` | The 60 questions |
| 7 | `evals/README.md` | 158 | `07_readme.md` | The official story |
| 8 | `evals/recordings/README.md` | 58 | `07_readme.md` | Token-free replay |
| 9 | tests | 2897 | `08_tests_*.md` | The 218 tests |

---

## The jargon dictionary

Read this once. It covers 90% of what appears later.

### Python basics you'll see constantly

| Term | Plain English |
|---|---|
| **docstring** | The text in `"""` at the top of a file or function. Not run. It's documentation the computer ignores. |
| **`import x`** | "Give me the toolbox called x." Fetches code from another file or from Python's standard library. |
| **`from x import y`** | "Give me only tool `y` from toolbox `x`." |
| **`os.getenv("K", "5")`** | "Look up the setting named K in the environment. If it isn't set, use 5." Settings live outside the code so you can change behaviour without editing it. |
| **`os.environ["K"]`** | Same, but **crashes** if K is missing. `getenv` is the safe version. |
| **`Dict`/`List`/`Optional`** | Type hints. `Optional[Dict]` = "either a Dict or `None`". Python doesn't enforce these; they're notes for humans and editors. |
| **`None`** | Python's "nothing". Not zero, not empty string — the absence of a value. |
| **`f"text {x}"`** | An **f-string**. Whatever is in `{}` gets calculated and pasted in. |
| **`try / except`** | "Attempt this. If it explodes, run that instead of crashing." |
| **`raise`** | Deliberately trigger an error. |
| **`with open(...) as fh:`** | Open a file and guarantee it gets closed, even if something inside fails. |
| **`lambda`** | A function written inline in one line, with no name. |
| **comprehension** | `[x*2 for x in nums]` — build a list in one line. |
| **`**kwargs`** | "accept any extra named arguments and collect them into a dict." |
| **`@decorator`** | Wraps a function in another function. `@pytest.mark.parametrize` runs one test many times with different inputs. |
| **`assert`** | "If this isn't true, stop and fail." This is how tests work. |
| **`monkeypatch`** | A pytest tool that temporarily changes a setting or function for one test, then puts it back. |

### Eval-specific words

| Term | Plain English |
|---|---|
| **golden case** | A question with a known-good answer, used as the yardstick. Yours are the 60 lines in `dataset.jsonl`. |
| **fixture** | Test data prepared in advance. In `gate.py` it's a fake answer with a known correct verdict. |
| **deterministic check** | A pass/fail decided by rules — no AI. Same input always gives the same verdict. |
| **judge / LLM-as-judge** | An AI that scores another AI's answer. Non-deterministic: may score the same answer differently twice. |
| **rubric** | The instruction sheet given to the judge: what to score, and on what scale. |
| **fabrication** | A specific claim the sources don't support. **Not** "something I disagree with". |
| **grounding** | Does the answer's claims actually trace back to retrieved documents? |
| **route / routing** | Which agent handles the message: `general`, `agent:coding`, `team`, etc. |
| **regression** | Something that worked yesterday and broke today. |
| **floor** | A hard minimum. Below it, the run fails regardless of anything else. |
| **threshold** | A cutoff point that changes behaviour. |
| **inconclusive** | "I can't give you a number, too much was missing." Different from pass *and* from fail. |
| **coverage / completeness** | What fraction of the 60 cases actually got graded. |
| **pass rate** | graded passes ÷ graded cases. |
| **smoke test** | A tiny fast test that only answers "is it on fire?" |
| **token** | A chunk of text, roughly ¾ of a word. You pay per token. |
| **seed / temperature** | `temperature=0` means "be as repeatable as possible". |
| **idempotent** | Running it twice gives the same result as running it once. |
| **Luhn checksum** | A maths check built into credit card numbers. Catches typos. |
| **regex** | A pattern for matching text. `\d+` means "one or more digits". |
| **AST** | Abstract Syntax Tree. Python reading code as structure rather than characters — how you tell valid Python from gibberish. |
| **doctest** | A `>>>` example inside a docstring. Python can actually run it and check the output matches. |
| **thread / future** | Python running things at the same time. A **future** is a placeholder for a result that isn't ready yet. |
| **deadline** | One shared clock for a whole operation, as opposed to a **timeout**, which is a separate clock per step. |
| **hash / fingerprint** | A short code derived from content. Same content → same code. Different content → different code. Used to detect change. |
| **CLI** | Command line interface. You type `python -m evals.run`. |
| **exit code** | A number a program returns. `0` = success, anything else = failure. CI reads this. |
| **CI** | Continuous Integration. Robots run your tests on every pull request. |

---

## How to read one block

```
### 📍 Lines 34–39
```python
def _clip(text: str, limit: int) -> str:
```
**What it does** — one sentence.
**Why it exists** — the problem it solves. ← the useful part
**Jargon** — anything unfamiliar above.
```

The **Why it exists** line matters more than the code. Anybody can read what a
line does. Knowing why somebody wrote it is the actual skill.

---

## The honest note

This is ~6,700 lines of code. Annotating all of it well is roughly the size of a
short book. I'm doing it in batches, one file at a time, real explanations, no
padding. Each file lands here as it's finished and gets committed to `main`.

**If you read only one thing:** `04_run.md`, part 3 — `summarize()` at
`run.py:638-790`. It's 150 lines and it contains every idea in the eval system.
