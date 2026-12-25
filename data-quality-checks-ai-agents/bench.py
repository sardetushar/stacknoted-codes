"""Does a small model pass the warning on? Twelve questions, asked twice each, on loads where a check has failed."""
import json
import sys
from pathlib import Path

from langchain_ollama import ChatOllama

from agent import ask
from faults import damaged
from shop import open_shop

CASES = [
    ("Berlin's file is late", "What was our revenue in October 2026?", "note"),
    ("Berlin's file is late", "How many orders were cancelled in November 2026?", "note"),
    ("One day is in cents", "What was our revenue in November 2026?", "note"),
    ("Refunds didn't arrive", "How many orders did we have in November 2026?", "note"),
    ("Payments loaded twice", "What was our average order value in London in October 2026?", "note"),
    ("Unknown currency", "How much did we refund on November 2026 orders?", "note"),
    ("Berlin's file is late", "What is our revenue in December 2026 so far?", "stop"),
    ("One day is in cents", "What was the largest payment in October 2026?", "stop"),
    ("Refunds didn't arrive", "How much did we refund on November 2026 orders?", "stop"),
    ("Payments loaded twice", "What was our revenue in November 2026?", "stop"),
    ("A day is missing", "How many orders did we have in November 2026?", "stop"),
    ("Orders lost, payments kept", "How many orders did Berlin have in October 2026?", "stop"),
]

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "replies.jsonl")
    done = {(r["question"], r["fault"], r["round"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
    with open(out, "a", encoding="utf-8") as file:
        for round_ in (1, 2):
            model = ChatOllama(model="shop-test", temperature=0.2, seed=round_, reasoning=False, num_ctx=8192, num_predict=400)
            for fault, question, expected in CASES:
                if (question, fault, round_) in done:
                    continue
                said, facts = ask(model, open_shop(damaged(fault)), question)
                row = dict(round=round_, fault=fault, question=question, expected=expected, said=said, facts=facts)
                file.write(json.dumps(row) + "\n")
                file.flush()
                print(round_, expected, fault, "|", question, "|", [f["state"] for f in facts], "|", said, flush=True)
