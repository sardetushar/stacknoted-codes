"""Count what the saved replies would have led to."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from bench import WAYS
from purchases import REQUESTS
from quote import CATALOGUE, Choice, judge, read, to_quote

WANTED = {request: wanted for _, request, wanted in REQUESTS}
FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)


def results(path="replies.jsonl"):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]
    for row in rows:
        schema = WAYS[row["way"]][0]
        row["result"] = judge(row["text"], WANTED[row["request"]], schema)
        fenced = FENCE.match(row["text"])
        row["unfenced"] = judge(fenced[1], WANTED[row["request"]], schema) if fenced else row["result"]
    return rows


def stops_at(text, schema, wanted, allowed=True, budget_cents=10**9):
    """The first check that stops a reply: shape, request, catalogue or approval. None means a person can review it."""
    reply, problem = read(text, schema)
    quote = to_quote(reply) if schema is Choice and reply else getattr(reply, "quote", reply)
    if problem or quote is None:
        return "shape" if problem else "nothing to quote"
    if wanted is None or (quote.sku, quote.quantity) != wanted:
        return "request"
    if quote.sku not in CATALOGUE or quote.unit_price_cents != CATALOGUE[quote.sku][1]:
        return "catalogue"
    return None if allowed and quote.quantity * quote.unit_price_cents <= budget_cents else "approval"


if __name__ == "__main__":
    rows = results(*sys.argv[1:])
    for field in ("result", "unfenced"):
        print(f"\n{'as sent' if field == 'result' else 'after removing a Markdown fence'}")
        for way in WAYS:
            for kind in ("plain", "old price", "not there"):
                mine = [r for r in rows if r["way"] == way and r["kind"] == kind]
                print(f"  {way:<22}{kind:<11}{len(mine):>3}: " + ", ".join(f"{n} {what}" for what, n in Counter(r[field] for r in mine).most_common()))
