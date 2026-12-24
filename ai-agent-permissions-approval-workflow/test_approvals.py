import threading

import pytest

from agent import CASES, Desk, build, scenario
from approvals import Approvals, level
from service import ChangeService

ARGS = {"environment": "production", "replicas": 8}


@pytest.mark.parametrize("args,expected", [
    ({"environment": "staging", "replicas": 3}, "allow"), (ARGS, "ask"), ({"environment": "Production", "replicas": 8}, "deny"),
    ({"environment": "production", "replicas": 0}, "deny"), ({"environment": "production", "replicas": 11}, "deny"), ({}, "deny")])
def test_levels(args, expected):
    assert level("set_replicas", args) == expected
    assert level("delete_service", args) == "deny"


@pytest.mark.parametrize("name,pause_only,bound,message", [
    ("approved and unchanged", 8, 8, "production set to 8"),
    ("count changed to 12 while waiting", 8, 12, "REFUSED: action or state changed"),
    ("arguments edited to 10 after approval", 10, 6, "REFUSED: action or state changed"),
    ("approved, then resumed 40 minutes later", 8, 6, "REFUSED: expired"),
    ("same approval used for a second request", 8, 8, "REFUSED: already used")])
def test_table_in_the_guide(name, pause_only, bound, message):
    assert scenario(False, **CASES[name])[0] == pause_only
    production, answers = scenario(True, **CASES[name])
    assert production == bound and answers[-1].endswith(message)


def test_requester_cannot_approve():
    with pytest.raises(PermissionError):
        Approvals().grant("set_replicas", ARGS, 6, "ana", "ana")


def test_no_approval_and_made_up_key():
    service = ChangeService(Approvals())
    assert service.set(**ARGS) == "REFUSED: no approval"
    assert service.set(**ARGS, approval="guess") == "REFUSED: no approval"
    assert service.writes == 0


def test_two_workers_cannot_spend_one_approval(tmp_path):
    path = tmp_path / "approvals.db"
    key, results, gate = Approvals(path).grant("set_replicas", ARGS, 6, "ana", "ben"), [], threading.Barrier(8)

    def spend():
        store = Approvals(path)
        gate.wait()
        results.append(store.use(key, "set_replicas", ARGS, 6))

    threads = [threading.Thread(target=spend) for _ in range(8)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert sorted(results) == ["already used"] * 7 + ["ok"]


def test_staging_change_does_not_pause():
    service = ChangeService(Approvals())
    done = build(service, Desk(), True, "staging").invoke({"messages": [("user", "Raise staging to 8.")]}, {"configurable": {"thread_id": "s"}})
    assert "__interrupt__" not in done and service.replicas == {"staging": 8, "production": 6}
