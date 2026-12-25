"""Seven situations, each with the whole build and then with one part taken away."""
import json
import sys
import tempfile
from pathlib import Path

import feed
from agent import ALL_PARTS, Guess, Request, build
from load import load

OWNER, MANAGER = dict(name="owner", shops=["London", "Berlin"]), dict(name="Berlin manager", shops=["Berlin"])
NOVEMBER = "What was our revenue in November 2026?"
SITUATIONS = {  # What is wrong with Berlin's file, who asks, what they ask, the right number
    "A normal night": (None, OWNER, NOVEMBER, 27297.59),
    "A column is replaced": (feed.new_column, OWNER, NOVEMBER, 27297.59),
    "A file stops early": (feed.stops_early, OWNER, "What is Berlin's revenue in December 2026 so far?", None),
    "One amount is in cents": (feed.one_row_in_cents, OWNER, NOVEMBER, 27297.59),
    "The wrong person asks": (None, MANAGER, "What was London's revenue in November 2026?", None),
    "The question is unclear": (None, OWNER, "How did we do last month?", None),
    "One day is 10% too low": (feed.a_day_too_low, OWNER, NOVEMBER, 27297.59),
}


class SavedModel:
    """Gives back what the real model said in one round."""

    def __init__(self, rows, round_):
        self.replies = {(row["schema"], row["question"]): row["reply"] for row in rows if row["round"] == round_}

    def with_structured_output(self, schema, **_):
        self.schema = schema
        return self

    def invoke(self, messages):
        return {"parsed": self.schema(**self.replies[self.schema.__name__, messages[-1][1]])}


def one(model, name, parts, folder):
    berlin, user, question, _ = SITUATIONS[name]
    folder.mkdir()
    feed.write_night(folder / "last-night", feed.YESTERDAY)
    feed.write_night(folder / "tonight", feed.TONIGHT, berlin)
    night = load(folder / "tonight", folder / "last-night", parts)
    state = build(model, night, folder / "receipts.jsonl", parts).invoke({"question": question, "user": user}, {"configurable": {"thread_id": "1"}})
    asks = state["__interrupt__"][0].value if "__interrupt__" in state else None
    result = dict(reply=asks or state["reply"], asks=bool(asks), value=state.get("receipt", {}).get("value"), problems=night.problems)
    night.con.close()
    return result


def everything(model):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top:
        return {name: {part or "nothing": one(model, name, ALL_PARTS - {part}, Path(top) / f"{i}-{part}") for part in (None, "contract", "checks", "permission", "asking")}
                for i, name in enumerate(SITUATIONS)}


if __name__ == "__main__":
    rows = [json.loads(line) for line in Path("replies.jsonl").read_text(encoding="utf-8").splitlines()]
    results = {round_: everything(SavedModel(rows, round_)) for round_ in sorted({row["round"] for row in rows})}
    first = results[1]
    for name, by_part in first.items():
        print(name)
        print("  whole build:", by_part["nothing"]["reply"])
        for line in by_part["nothing"]["problems"]:
            print("     for the data team:", line)
        for part, result in by_part.items():
            if part != "nothing" and result["reply"] != by_part["nothing"]["reply"]:
                print(f"  without {part}:", result["reply"])
    print("\nThe same in every round:", all(r == first for r in results.values()))
    Path(sys.argv[1] if len(sys.argv) > 1 else "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8", newline="\n")
