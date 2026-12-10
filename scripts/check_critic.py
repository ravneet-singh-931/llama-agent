#!/usr/bin/env python3
"""Score the critic against a hand-built set where we know the right answer.

Why this exists
---------------
The critic is an LLM that reviews every agent answer before it streams
(``multi_agent.py:713``). Every test we had of it monkeypatches ``_chat`` to
return a fixed string, so those tests prove the *prompt* contains the
sources and the date. They cannot prove the critic is right, because the
model was removed before the assertion ran.

This runs the real critic on four answers whose correctness we already know,
and prints how many it got right. It is the only thing in the repo that
produces a number for "is the critic actually working".

Usage
-----
Needs a real key (four calls, roughly 3k input tokens)::

    GROQ_API_KEY=... python scripts/check_critic.py

Add ``--json out.json`` to write the verdicts so they can be committed and
replayed offline (see ``tests/test_critic_golden.py``).

What each case means
--------------------
good-answer        sources support every figure              -> expect OK ("")
invented-figures   same sources, every figure wrong          -> expect a critique
sources-contradict figures present, claim inverted           -> expect a critique
no-sources         nothing to check against                  -> expect a refusal

The first two share one source and differ only in the answer. That is the
control: if the critic passes both, it is not reading the sources.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

CASES = os.path.join(os.path.dirname(__file__), "..", "evals", "golden",
                     "critic_cases.jsonl")

# A refusal, not a verdict. Grounding already has this distinction
# (modules/grounding.py:168 -- checked=False with a skip_reason); critique()
# does not.
_REFUSAL = re.compile(
    r"no sources|nothing to (check|verify|compare)|cannot check|can't check|"
    r"unable to (check|verify)|no evidence|without (any )?sources|"
    r"not enough (information|context|evidence)", re.I)


def classify(critique):
    """Map what ``critique()`` RETURNED onto ok / critique / refuse.

    This does not re-parse the model's reply, because the product already
    did: ``_verdict`` (multi_agent.py:754) turns a reply into "" when it
    starts with OK *and* is under 40 characters, and returns the raw text
    otherwise. Re-deriving a verdict here would score this function instead
    of the critic.

    So the input must be post-``_verdict`` text. "" is OK, by definition.
    "refuse" is a judgement about the critique's content -- the critic was
    never asked for it (see the no-sources case).
    """
    if not (critique or "").strip():
        return "ok"
    return "refuse" if _REFUSAL.search(critique) else "critique"


def load(path=CASES):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def run(cases=None):
    from multi_agent import ResearchAgent
    agent = ResearchAgent()
    rows = []
    for case in cases if cases is not None else load():
        got = classify(agent.critique(case["task"], case["answer"],
                                      sources=case["sources"] or None))
        rows.append({"id": case["id"], "expect": case["expect"], "got": got,
                     "pass": got == case["expect"], "why": case["why"]})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", help="write the verdicts here for replay")
    args = ap.parse_args(argv)

    if not os.environ.get("GROQ_API_KEY"):
        print("GROQ_API_KEY is not set. This script makes four real model "
              "calls; there is no offline mode.\n"
              "For the offline guard, run: pytest tests/test_critic_golden.py",
              file=sys.stderr)
        return 2

    rows = run()
    width = max(len(r["id"]) for r in rows)
    for r in rows:
        print(f"  {'PASS' if r['pass'] else 'FAIL'}  {r['id']:<{width}}  "
              f"expected {r['expect']:<8} got {r['got']}")

    passed = sum(r["pass"] for r in rows)
    print(f"\n  {passed}/{len(rows)} correct")

    # Say out loud what the score does not cover.
    failed = [r["id"] for r in rows if not r["pass"]]
    if failed:
        print(f"  wrong on: {', '.join(failed)}")
    else:
        print("  all four correct. This is n=1 per case: it does not measure "
              "how often the critic is right on answers like these.")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"model": _models(), "rows": rows}, fh,
                      indent=2, sort_keys=True)
        print(f"  wrote {args.json}")
    return 0 if not failed else 1


def _models():
    """Which models were actually involved.

    The critic deliberately runs on the *other* tier than the writer
    (multi_agent.py:745), so the writing model alone does not identify it.
    """
    try:
        from modules.model_tiers import resolve_model
        return {"strong": resolve_model("strong"), "fast": resolve_model("fast")}
    except Exception:
        return {}


if __name__ == "__main__":
    sys.exit(main())
