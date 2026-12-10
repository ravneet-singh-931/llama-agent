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
    no longer what this model produces. The recorded score is pinned below so
    that re-recording after a code change shows up as a diff in this test
    rather than as a quietly different number in a document.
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
        assert row["got"] in ("ok", "critique", "refuse"), row["got"]
        # the recorded pass flag must agree with its own two fields
        assert row["pass"] == (row["got"] == row["expect"]), case["id"]

    # ---- the measurement, as measured ----
    # Two runs on the author's machine, 2026-12-10:
    #   before the no-sources fix: 3/4, failing ['no-sources'] (got ok)
    #   after:                     4/4, failing []
    # The only verdict that moved was no-sources, ok -> refuse. The other three
    # were already correct and stayed correct, which is what a targeted fix
    # should look like.
    #
    # Do not read this as "the critic can no longer be fooled". _uncheckable()
    # fires on NUMERIC claims only, so an evidence-free false statement with no
    # numbers ("Einstein invented the telephone") does not engage the rule.
    # That case is unmeasured, and is named as unmeasured in AGENT_FINDINGS.md.
    score = sum(r["pass"] for r in rec["rows"])
    failing = sorted(r["id"] for r in rec["rows"] if not r["pass"])
    assert (score, failing) == (4, []), (
        f"the recorded score changed: {score}/4, failing {failing}. "
        "That is a real result -- record it, do not loosen this assertion.")


# --------------------------------------------------------------- the fix
# Measured, 2026-12-10: the critic scored 3/4 on this set. It passed
# good-answer, invented-figures and sources-contradict -- so it really does
# read the source -- and answered **OK** to `no-sources`, where there was no
# source at all. The two bugs below are what that exposed.

def test_no_sources_and_a_numeric_claim_asks_the_critic_not_to_pass():
    """The prompt must say the answer is unverifiable.

    Not a style check: without this sentence the critic has one output for
    two different situations, and '' is read as a pass.
    """
    from types import SimpleNamespace as NS
    from multi_agent import ResearchAgent

    agent = ResearchAgent()
    seen = []
    agent._chat = lambda messages, max_tokens=None: (
        seen.append(messages), NS(choices=[NS(message=NS(content="OK"))]))[1]

    class Boom:
        class chat:
            class completions:
                @staticmethod
                def create(**kw):
                    raise RuntimeError("no network")

    agent.client = Boom()
    case = _cases()[3]
    agent.critique(case["task"], case["answer"], sources=None)
    assert "NO SOURCES WERE PROVIDED" in seen[0][0]["content"]


def test_the_no_source_rule_does_not_fire_on_the_cases_that_have_sources():
    """Over-firing would turn every sourced review into a refusal."""
    from multi_agent import ResearchAgent
    for case in _cases()[:3]:
        assert not ResearchAgent._uncheckable(case["answer"], case["sources"]), case["id"]


def test_the_no_source_rule_does_not_fire_on_an_answer_with_nothing_to_check():
    """A poem has no figures to source. Refusing it would break the critic on
    every legitimate creative answer."""
    from multi_agent import ResearchAgent
    assert not ResearchAgent._uncheckable("The sea is wide and calm.", [])


def test_the_no_source_rule_fires_only_on_evidence_free_numeric_claims():
    from multi_agent import ResearchAgent
    assert ResearchAgent._uncheckable("Node 25 is current, Node 24 is LTS.", [])
    # whitespace-only "sources" are not evidence
    assert ResearchAgent._uncheckable("15% of 200 is 30.", ["", "   \n"])


def test_the_team_critic_receives_the_evidence_its_steps_retrieved():
    """The non-streaming @team path called critique(task, final_result) with no
    sources, so the reviewer of a five-agent synthesis saw no evidence at all.
    The streaming path at :1908 always passed them."""
    import os
    import multi_agent as ma

    orch = ma.MultiAgentOrchestrator()
    orch._plan_dag = lambda task: [{"id": "s1", "agent": "research",
                                    "instruction": "look it up", "depends_on": []}]
    orch._topo_levels = lambda steps: ([["s1"]], True)
    orch._build_step_prompt = lambda *a, **k: "prompt"
    seen = {}

    class FakeAgent:
        def execute(self, task, critique=False, reflect=False, sources=None):
            sources.extend(["REAL TOOL OUTPUT: price is $0.59"])
            return "The price is $0.59."

        def critique(self, task, answer, sources=None):
            seen["sources"] = list(sources or [])
            return ""

    orch.agents = {"research": FakeAgent(), "analyzer": FakeAgent()}
    old = os.environ.get("AGENT_CRITIQUE")
    os.environ["AGENT_CRITIQUE"] = "1"
    try:
        orch.collaborate("what does it cost")
    finally:
        if old is None:
            os.environ.pop("AGENT_CRITIQUE", None)
        else:
            os.environ["AGENT_CRITIQUE"] = old
    assert seen["sources"] == ["REAL TOOL OUTPUT: price is $0.59"]


def test_an_agent_whose_execute_has_no_sources_parameter_still_runs():
    """Custom and older agents must not be broken by the out-parameter."""
    import os
    import multi_agent as ma

    orch = ma.MultiAgentOrchestrator()
    orch._plan_dag = lambda task: [{"id": "s1", "agent": "research",
                                    "instruction": "x", "depends_on": []}]
    orch._topo_levels = lambda steps: ([["s1"]], True)
    orch._build_step_prompt = lambda *a, **k: "prompt"

    class LegacyAgent:
        def execute(self, task, critique=False, reflect=False):
            return "legacy answer"

        def critique(self, task, answer, sources=None):
            return ""

    orch.agents = {"research": LegacyAgent(), "analyzer": LegacyAgent()}
    old = os.environ.get("AGENT_CRITIQUE")
    os.environ["AGENT_CRITIQUE"] = "1"
    try:
        out = orch.collaborate("anything")
    finally:
        if old is None:
            os.environ.pop("AGENT_CRITIQUE", None)
        else:
            os.environ["AGENT_CRITIQUE"] = old
    assert "legacy answer" in out


def test_the_no_source_rule_does_not_cover_a_false_claim_with_no_numbers():
    """A stated limit, pinned so it cannot be quietly assumed away.

    `_uncheckable` keys on a numeric claim, because that is what
    `grounding.extract_claims` returns. A false statement with no figures and
    no sources does not engage the rule, so the critic is still free to answer
    OK to it. Measured 2026-12-10; the 4/4 score does not cover this case.
    """
    from multi_agent import ResearchAgent
    assert not ResearchAgent._uncheckable("Einstein invented the telephone.", [])
    assert not ResearchAgent._uncheckable("The Eiffel Tower is in Berlin.", [])
