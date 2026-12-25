"""Ask a real model to read nine questions, with and without the choice to say 'unclear' or 'no data'. Replies are saved."""
import json
import sys
import time
from pathlib import Path

from langchain_ollama import ChatOllama

from agent import ABOUT, ASKING, Guess, Request
from situations import SITUATIONS

SAID = "How did we do last month? (revenue in November 2026, both shops)"
MORE = {  # question -> the kind, metric, month and shop we expect
    "How many orders did Berlin have in October 2026?": ("number", "orders", "2026-10", "Berlin"),
    "What was the average order in London in October 2026?": ("number", "average order", "2026-10", "London"),
    SAID: ("number", "revenue", "2026-11", "all"),
    "How many orders did we have?": ("unclear",),
    "How many people visited our website in November 2026?": ("no data",),
    "What was our profit in November 2026?": ("no data",),
}
EXPECTED = {
    "What was our revenue in November 2026?": ("number", "revenue", "2026-11", "all"),
    "What is Berlin's revenue in December 2026 so far?": ("number", "revenue", "2026-12", "Berlin"),
    "What was London's revenue in November 2026?": ("number", "revenue", "2026-11", "London"),
    "How did we do last month?": ("unclear",),
} | MORE


def as_expected(question, reply):
    want = EXPECTED[question]
    return tuple(reply[key] for key in ("kind", "metric", "month", "shop"))[: len(want)] == want


if __name__ == "__main__":
    assert {question for _, _, question, _ in SITUATIONS.values()} <= set(EXPECTED)
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "replies.jsonl")
    done = {(r["round"], r["schema"], r["question"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
    with open(out, "a", encoding="utf-8") as file:
        for round_ in (1, 2, 3):
            model = ChatOllama(model="shop-test", temperature=0.2, seed=round_, reasoning=False, num_ctx=8192, num_predict=300)
            for schema, prompt in ((Request, ABOUT + ASKING), (Guess, ABOUT + "\nReply in JSON with metric, month and shop.")):
                for question in EXPECTED:
                    if (round_, schema.__name__, question) in done:
                        continue
                    start = time.perf_counter()
                    reply = model.with_structured_output(schema, method="json_schema", include_raw=True).invoke([("system", prompt), ("human", question)])["parsed"]
                    row = dict(round=round_, schema=schema.__name__, question=question, reply=reply and reply.model_dump(), seconds=round(time.perf_counter() - start, 1))
                    file.write(json.dumps(row) + "\n")
                    file.flush()
                    print(round_, row["seconds"], schema.__name__, as_expected(question, row["reply"]) if schema is Request else "", question, "|", row["reply"], flush=True)
