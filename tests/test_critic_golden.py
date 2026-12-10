"""The critic's four-case set: the file is sound, and the wiring is intact.

What this can and cannot prove
------------------------------
Offline it can prove the *plumbing*: the cases are shaped as intended, the
control pair really does share one source, and the sources and date reach the
critic's prompt.

Offline it cannot prove the critic is right. That needs a real model, so it
only happens when someone runs ``scripts/check_critic.py`` and commits the
verdicts; ``test_recorded_verdicts_still_match`` then replays them.

The distinction matters because every previous critic test monkeypatched
``_chat`` to return a fixed string (``_fake_chat(captured, "OK")``). Those
tests pass no matter what the model does, which is why nothing in this repo
has ever measured the critic.
"""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

HERE = os.path.dirname(__file__)
CASES = os.path.join(HERE, "..", "evals", "golden", "critic_cases.jsonl")
RECORDING = os.path.join(HERE, "..", "evals", "golden", "critic_verdicts.json")


def _cases():
    with open(CASES, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def test_the_golden_set_has_the_four_cases_it_claims():
    cases = _cases()
    assert [c["expect"] for c in cases] == ["ok", "critique", "critique", "refuse"]
    assert len({c["id"] for c in cases}) == 4, "duplicate case id"


def test_the_first_two_share_one_source_and_differ_only_in_the_answer():
    """The control. If these drift apart, the pair stops testing the critic
    and starts testing two unrelated prompts."""
    good, bad = _cases()[0], _cases()[1]
    assert good["task"] == bad["task"]
    assert good["sources"] == bad["sources"]
    assert good["answer"] != bad["answer"]


def test_the_contradiction_case_has_every_figure_in_its_source():
    """This case must be unwinnable by string matching.

    Grounding can only ask whether a figure APPEARS in the sources
    (modules/grounding.py:166). If it were the only check, this case would
    pass: 62, 76 and 14 are all in the source. Only a reader can see that the
    answer says the opposite of what the source says.
    """
    from modules import grounding
    case = _cases()[2]
    report = grounding.check(case["answer"], case["sources"],
                             min_source_chars=1)
    assert report.checked
    assert not report.unsupported, (
        "a figure is missing from the source, so this case is testing "
        f"grounding, not the critic: {report.unsupported}")


def test_the_no_source_case_really_has_no_sources():
    case = _cases()[3]
    assert case["sources"] == []
    from multi_agent import _evidence_block
    assert _evidence_block([]) == "", (
        "an empty source list must add nothing to the prompt")


def test_the_critic_is_passed_the_sources_and_the_date(monkeypatch):
    """The one thing an offline test CAN prove, and only about the prompt."""
    from multi_agent import ResearchAgent
    from modules.prompt_rules import today_str

    agent = ResearchAgent()
    seen = []

    def _chat(messages, **kw):
        seen.append(messages)
        from types import SimpleNamespace as NS
        return NS(choices=[NS(message=NS(content="OK"))])

    monkeypatch.setattr(agent, "_chat", _chat)
    case = _cases()[0]
    agent.critique(case["task"], case["answer"], sources=case["sources"])

    system, user = seen[0][0]["content"], seen[0][1]["content"]
    assert today_str() in system, "the critic cannot judge recent facts undated"
    assert case["sources"][0][:60] in user, "the source never reached the critic"
    assert case["answer"] in user


def test_classify_reads_what_critique_returns_not_the_raw_reply():
    """``_verdict`` already collapsed 'OK' into '' (multi_agent.py:754).

    classify() must not re-derive a verdict from the text, or the score would
    measure the harness instead of the critic.
    """
    sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
    from check_critic import classify

    assert classify("") == "ok"                       # the critic said OK
    assert classify("  \n ") == "ok"
    assert classify("- 1,200 tokens/s is not in the sources.") == "critique"
    assert classify("no sources to check against") == "refuse"


@pytest.mark.skipif(not os.path.exists(RECORDING),
                    reason="no recording yet: run scripts/check_critic.py "
                           "--json evals/golden/critic_verdicts.json")
def test_recorded_verdicts_still_match():
    """Replay. A change here means the critic's behaviour changed.

    It does not mean the recorded verdicts were right -- only that they are
    no longer what this model produces.
    """
    with open(RECORDING, encoding="utf-8") as fh:
        rec = json.load(fh)
    assert rec["model"], "a recording without the model name cannot be replayed"
    by_id = {r["id"]: r for r in rec["rows"]}
    assert set(by_id) == {c["id"] for c in _cases()}
    for case in _cases():
        row = by_id[case["id"]]
        assert row["expect"] == case["expect"], (
            f"{case['id']}: the case file changed but the recording did not; "
            "re-record rather than editing the expectation to match")
