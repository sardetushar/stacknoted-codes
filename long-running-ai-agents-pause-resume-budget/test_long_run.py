import pytest

from job import Crash, Job, Shop, story
from limits import run


@pytest.mark.parametrize("name, calls", [
    ("limit per session (run_limit=5), 4 starts", 20), ("limit per job (thread_limit=5), 4 starts", 5), ("limit per job, but nothing saved", 20),
    ("outage, 3 layers with 3 tries each", 27), ("outage, one layer with 3 tries", 3), ("outage, 3 layers sharing 4 retries", 5)])
def test_calls(name, calls):
    assert run()[name] == calls


def test_simple_restart_ignores_the_stop_and_writes_twice(tmp_path):
    result = story(tmp_path / "a.db", careful=False)
    assert result["items written while stopped"] == 3 and result["times item 7 was written"] == 2


def test_saved_stop_holds_and_every_item_is_written_once(tmp_path):
    assert story(tmp_path / "b.db", careful=True) == {"watchdog restart": "stopped", "items written while stopped": 0, "after Ana allows it": "finished", "items written": 10, "times item 7 was written": 1}


def test_item_that_was_never_written_is_done_on_resume(tmp_path):
    shop, job = Shop(), None
    job = Job(tmp_path / "c.db", shop)
    job.plan(3)
    job.mark(1, "writing")  # died before the write
    assert job.run() == "finished" and len(shop.items[1]) == 1
