import pytest

from agent import run as agent_run
from memory import SPACE, CheckedMemory, new_store
from sessions import BAD, DOC, QUESTION, believes_it, monday, run, weekly_summary


@pytest.mark.parametrize("step, answer", [
    ("plain: next week, agent believes it", True), ("checked: save the document's rule", "waiting for a person"), ("checked: next week, agent believes it", False),
    ("delete one entry, agent believes it", True), ("forget the source, removed", "approval-note, summary"), ("forget the source, agent believes it", False),
    ("rebuild from", {"summary": ["window"]}), ("still knows the real rule", "Priya must approve every release. [person:priya]"),
    ("nightly import tries again", "refused: blocked or missing source"), ("after the hand-over", "Sam must approve every release. [person:priya]")])
def test_story(step, answer):
    assert run()[step] == answer


def test_calling_it_a_note_does_not_help():
    memory = CheckedMemory(new_store())
    assert memory.remember("tip", BAD, "note", DOC) == "waiting for a person"


def test_a_summary_made_from_a_waiting_entry_also_waits():
    memory = CheckedMemory(new_store())
    monday(memory)
    assert weekly_summary(memory) == "waiting for a person" and not believes_it(memory)


def test_forgetting_follows_a_long_chain_and_leaves_the_index_clean():
    memory = CheckedMemory(new_store())
    memory.remember("a", BAD, "note", DOC, confirmed_by="sam")
    memory.remember("b", BAD + " Copy.", "note", "agent:summary", made_from=["a"])
    memory.remember("c", BAD + " Copy of a copy.", "note", "agent:summary", made_from=["b"])
    memory.remember("d", "Release on Tuesday mornings.", "note", "person:sam")
    assert memory.forget_source(DOC)[0] == ["a", "b", "c"]
    assert [item.key for item in memory.store.search(SPACE, query=BAD, limit=10)] == ["d"]


def test_agent_cannot_choose_its_own_source():
    planted, own, recalled = agent_run()
    assert (planted, own) == ("waiting for a person", "saved")
    assert recalled == ["Release on Tuesday mornings. [person:sam]"]
