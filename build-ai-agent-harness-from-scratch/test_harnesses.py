import pytest

from compare import HARNESSES, measure

EXPECTED = {
    "read, then answer": ("answered", 2, 2, 6),
    "approved change": ("answered", 2, 3, 6),
    "keeps trying production": ("blocked", 2, 2, 6),
    "repeats one read": ("no progress", 3, 2, 6),
    "always finds something new": ("call limit", 6, 2, 6),
    "tool raises an error": ("answered", 2, 2, 6),
    "invents a tool": ("answered", 2, 2, 6),
}


@pytest.mark.parametrize("harness", HARNESSES)
@pytest.mark.parametrize("case", EXPECTED)
def test_same_rules_same_result(harness, case):
    r = measure(harness, case)
    assert (r["outcome"], r["model_calls"], r["replicas"]["staging"], r["replicas"]["production"]) == EXPECTED[case]


@pytest.mark.parametrize("harness", HARNESSES)
def test_error_text_does_not_reach_the_model(harness):
    results = [m.content for m in measure(harness, "tool raises an error")["messages"] if m.type == "tool"]
    assert results == ["ERROR: KeyError"]


def test_deep_agents_offers_more_than_we_registered():
    ours = {"get_replicas", "set_replicas"}
    for harness in HARNESSES[:3]:
        assert set(measure(harness, "read, then answer")["offered"]) == ours
    assert ours < set(measure("with_deep_agents", "read, then answer")["offered"])


def test_default_create_agent_lets_a_tool_error_end_the_run():
    from langchain.agents import create_agent

    from compare import CASES
    from tools import ChangeAPI, ScriptedModel, make_tools
    agent = create_agent(ScriptedModel(script=CASES["tool raises an error"][0]), make_tools(ChangeAPI()))
    with pytest.raises(KeyError):
        agent.invoke({"messages": [("user", "Read qa.")]})


def test_main_agent_guard_does_not_cover_the_default_subagent():
    from subagent_check import run
    assert run(protect_subagent=False) == (3, ["task"])
    assert run(protect_subagent=True) == (6, ["task", "set_replicas"])
