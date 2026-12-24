import pytest

from compare import run
from flow import build
from handoff import Coordinator, Task


@pytest.mark.parametrize("name, answer", [
    ("the right agent, current plan", "accepted"), ("same reply again", "ignored: already have a result"), ("another agent answers", "rejected: not this agent's task"),
    ("made for the old guest count", "rejected: made for an old plan"), ("another customer's price", "rejected: another customer"),
    ("price as text, plus an instruction", "rejected: price is not valid"), ("arrives after the deadline", "rejected: too late")])
def test_reply(name, answer):
    trusted, checked = run()[name]
    assert trusted.startswith("accepted") and checked == answer


def test_extra_field_alone_is_rejected():
    c = Coordinator()
    c.assign(Task(id="t", customer="noor", assigned_to="a", goal="g", plan_version=1, due=60))
    assert c.receive("a", {"task_id": "t", "customer": "noor", "plan_version": 1, "status": "done", "price": 1, "next_step": "pay now"}, 1) == "rejected: next_step is not valid"


def test_both_workers_join():
    summary = build(Coordinator()).invoke({"guests": 80})["summary"]
    assert summary == {"answers": {"menu-supplier": "accepted", "venue-agent": "accepted"}, "missing": [], "total": 5700.0}


def test_one_failure_leaves_no_total():
    summary = build(Coordinator()).invoke({"guests": 140})["summary"]
    assert summary["missing"] == ["venue-agent"] and summary["total"] is None and summary["answers"]["menu-supplier"] == "accepted"
