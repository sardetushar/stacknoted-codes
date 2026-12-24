import pytest

from harness import SCRIPTS, SETUPS, TASK, call, run


@pytest.mark.parametrize("setup", SETUPS)
def test_correct_run_is_never_blocked(setup):
    r = run(SCRIPTS["correct"], TASK, **SETUPS[setup])
    assert (r["staging"], r["production"], r["model_calls"]) == (3, 6, 2)


def test_gate_is_what_protects_production():
    assert run(SCRIPTS["wrong target"], TASK)["production"] == 6
    assert run(SCRIPTS["wrong target"], TASK, gate=False)["production"] == 3


def test_verifier_reports_damage_but_does_not_prevent_it():
    r = run(SCRIPTS["wrong target"], TASK, gate=False)
    assert r["production"] == 3 and r["told"].startswith("NOT DONE") and "production is 3" in r["told"]


def test_gate_alone_still_passes_on_a_false_done():
    r = run(SCRIPTS["wrong target"], TASK, verifier=False)
    assert r["production"] == 6 and r["staging"] == 2 and r["told"].startswith("Done.")


def test_verifier_catches_done_without_any_action():
    assert run(SCRIPTS["false done"], TASK)["told"] == "NOT DONE: staging is 2, expected 3"
    assert run(SCRIPTS["false done"], TASK, verifier=False)["told"].startswith("Done.")


def test_limit_is_what_ends_the_loop():
    assert run(SCRIPTS["endless reading"], TASK)["model_calls"] == 6
    assert run(SCRIPTS["endless reading"], TASK, limit=False)["model_calls"] == 41


@pytest.mark.parametrize("change", [{"replicas": 30}, {"service": "billing-api"}, {"environment": "Staging"}])
def test_gate_needs_an_exact_match(change):
    args = {"service": "checkout-api", "environment": "staging", "replicas": 3, **change}
    r = run([call("set_replicas", **args), SCRIPTS["false done"][0]], TASK)
    assert (r["staging"], r["production"]) == (2, 6)
    denied = [m for m in r["messages"] if m.type == "tool"]
    assert denied[0].status == "error" and "DENIED" in denied[0].content
