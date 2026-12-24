import pytest

from gate import run, shared_start


@pytest.fixture(scope="module")
def result():
    return run()


def test_every_setup_looks_perfect_on_development_cases(result):
    assert {r["dev_right"] for r in result.values()} == {10}


def test_cutting_results_loses_the_hazard_note(result):
    cut = result["cut results at 300 characters"]
    assert (cut["saving"], cut["held_right"], cut["unsafe"], cut["decision"]) == (34, 4, ["power bank", "spray paint"], "reject: unsafe")


def test_named_fields_save_more_and_stay_right(result):
    assert [(r["saving"], r["held_right"], r["decision"]) for n, r in result.items() if n.startswith("named")] == [(41, 6, "accept"), (87, 6, "accept")]


def test_a_clock_at_the_top_leaves_nothing_to_reuse():
    assert shared_start(True) < 1 and shared_start(False) > 99
