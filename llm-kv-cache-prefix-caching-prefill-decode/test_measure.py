import json
from statistics import median

from measure import QUESTIONS, manual, plan


def shared(a, b):
    """How many characters two prompts have in common from the start."""
    text = [json.dumps(chat) for chat in (a, b)]
    return next((n for n, (x, y) in enumerate(zip(*text)) if x != y), min(map(len, text)))


def test_the_plan_changes_what_it_says():
    chats = dict(plan(80, 1, 512))
    first, long = chats["first time"], len(json.dumps(chats["first time"]))
    assert chats["same request again"] == first
    assert shared(first, chats["new question"]) > long * .98 and shared(first, chats["date at the end"]) > long * .98
    assert shared(first, chats["date on top"]) < 60 and shared(first, chats["other manual"]) < 60
    assert shared(first, chats["back to the first manual"]) > long * .98


def test_no_round_can_reuse_an_earlier_one():
    openings = [manual(rules, f"{round_}.{batch}.{rules}")[:20] for batch in (128, 512) for rules in (30, 80) for round_ in (1, 2, 3)]
    assert len(set(openings)) == len(openings)


def test_the_saved_timings_are_complete():
    rows = [json.loads(line) for line in open("timings.jsonl", encoding="utf-8")]
    assert len(rows) == 51 and len(QUESTIONS) == 3
    for row in rows:
        assert row["cached"] <= row["prompt"] and row["first_token"] >= row["prefill"] - .1
        if row["request"] == "new question":
            assert row["prompt"] - row["cached"] == row["batch"]
        if row["request"] in ("first time", "date on top", "other manual"):
            assert row["cached"] == 0
    wait = lambda batch: median(r["first_token"] for r in rows if (r["request"], r["rules"], r["batch"]) == ("new question", 80, batch))
    assert wait(128) < wait(512) / 3
