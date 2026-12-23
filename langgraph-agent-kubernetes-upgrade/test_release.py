"""What a paused run does when the next release renames or adds a step. Runs without a cluster or database."""
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphDrained
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import RunControl

CONFIG = {"configurable": {"thread_id": "ticket-1042"}}


class State(TypedDict):
    done: Annotated[list[str], operator.add]


def release(saver, names, control=None):
    graph = StateGraph(State)
    for name in names:
        def step(state, name=name):
            if control and name == "refund":
                control.request_drain("pod is going away")
            return {"done": [name]}
        graph.add_node(name, step)
    for a, b in zip([START, *names], [*names, END]):
        graph.add_edge(a, b)
    return graph.compile(checkpointer=saver)


def pause_after_refund():
    saver, control = InMemorySaver(), RunControl()
    graph = release(saver, ["refund", "update_ticket", "tell_customer"], control)
    try:
        graph.invoke({"done": []}, CONFIG, control=control, durability="sync")
        raise AssertionError("the run should have drained")
    except GraphDrained:
        assert graph.get_state(CONFIG).next == ("update_ticket",)
    return saver


def resume(names):
    graph = release(pause_after_refund(), names)
    before = graph.get_state(CONFIG).next
    result = graph.invoke(None, CONFIG)
    return before, result["done"], graph.get_state(CONFIG).next


def test_same_release_continues():
    assert resume(["refund", "update_ticket", "tell_customer"]) == (("update_ticket",), ["refund", "update_ticket", "tell_customer"], ())


def test_added_later_step_runs():
    assert resume(["refund", "update_ticket", "survey", "tell_customer"])[1] == ["refund", "update_ticket", "survey", "tell_customer"]


def test_renamed_step_is_skipped_without_an_error():
    """Seen on LangGraph 1.3.6. The documentation says such a run fails, so check this again after an upgrade."""
    assert resume(["refund", "update_crm", "tell_customer"]) == ((), ["refund"], ())


if __name__ == "__main__":
    for label, names in (("same steps", ["refund", "update_ticket", "tell_customer"]),
                         ("one step added", ["refund", "update_ticket", "survey", "tell_customer"]),
                         ("step renamed", ["refund", "update_crm", "tell_customer"])):
        before, done, _ = resume(names)
        print(f"{label:<15} -> next: {', '.join(before) or '(nothing)':<15} finished: {', '.join(done)}")
