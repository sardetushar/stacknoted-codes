"""Ask one local model every question through every route, several times, and save each reply.

python bench.py                 three runs with the model's thinking switched off
python bench.py --route "semantic layer" --judge-first --out results-judge-first.jsonl
"""
import argparse
import json
import tempfile
import time
from pathlib import Path

from langchain_ollama import ChatOllama

from questions import QUESTIONS
from routes import RULES, LayerRoute, SqlRoute, ask
from score import score
from shop import open_shop


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--model", default="shop-test")
    options.add_argument("--runs", type=int, default=3)
    options.add_argument("--think", action="store_true")
    options.add_argument("--temperature", type=float, default=0.2)
    options.add_argument("--route", help="ask through this route only")
    options.add_argument("--judge-first", action="store_true", help="make the model say whether it can answer before it writes anything")
    options.add_argument("--only", type=int, help="ask only the first N questions")
    options.add_argument("--out", default="results.jsonl")
    o = options.parse_args()

    con = open_shop()
    done = set()
    if Path(o.out).exists():  # Carry on after an interruption.
        done = {(r["run"], r["route"], r["question"]) for r in map(json.loads, Path(o.out).read_text(encoding="utf-8").splitlines())}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work, open(o.out, "a", encoding="utf-8") as out:
        routes = {"SQL, tables only": SqlRoute(con), "SQL, with written rules": SqlRoute(con, RULES), "semantic layer": LayerRoute(work)}
        for run in range(1, o.runs + 1):
            model = ChatOllama(model=o.model, temperature=o.temperature, seed=run, reasoning=o.think, num_ctx=8192, num_predict=6000 if o.think else 800, keep_alive="10m")
            for name, route in routes.items():
                if o.route not in (None, name):
                    continue
                for group, question, expected in QUESTIONS[:o.only]:
                    if (run, name, question) in done:
                        continue
                    start = time.perf_counter()
                    result = ask(model, route, question, o.judge_first)
                    line = dict(run=run, route=name, group=group, question=question, expected=expected, outcome=score(result, expected),
                                seconds=round(time.perf_counter() - start, 1), **result)
                    out.write(json.dumps(line) + "\n")
                    out.flush()
            print(f"run {run} finished", flush=True)


if __name__ == "__main__":
    main()
