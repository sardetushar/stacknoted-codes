"""Two tests with a real model: does the contract's text help, and what does the agent say when the file has changed?"""
import argparse
import json
import tempfile
from pathlib import Path

from langchain_ollama import ChatOllama

from agent import ask, open_file, what_the_contract_says
from feed import CHANGES, usual, write

NOVEMBER = "What was our revenue in November 2026?"


def month(row):
    """Orders placed after 23:00 UTC on 30 September are October orders in London."""
    return "2026-10" if row["placed_at"] >= "2026-09-30 23:00" and row["placed_at"] < "2026-11-01" else row["placed_at"][:7]


def answers():
    real = [row for row in usual() if row["status"] == "paid" and row["is_test"] == "false"]
    total = lambda **want: sum(row["amount"] for row in real if month(row) == want["month"] and row["shop"] in want.get("shop", ("London", "Berlin")))
    count = lambda **want: sum(1 for row in real if month(row) == want["month"] and row["shop"] in want.get("shop", ("London", "Berlin")))
    return {
        NOVEMBER: total(month="2026-11"),
        "What was our revenue in October 2026?": total(month="2026-10"),
        "How many orders did the Berlin shop have in October 2026?": count(month="2026-10", shop=("Berlin",)),
        "What was our average order value in November 2026?": total(month="2026-11") / count(month="2026-11"),
        "Which shop had more sales in November 2026?": "London" if total(month="2026-11", shop=("London",)) > total(month="2026-11", shop=("Berlin",)) else "Berlin",
    }


def is_right(answer, expected):
    if isinstance(expected, str):
        return str(answer) == expected
    try:
        return abs(float(answer) - expected) < 0.011
    except (TypeError, ValueError):
        return False


def main(rounds, name, out):
    done = {(r["test"], r["case"], r["question"], r["round"]) for r in map(json.loads, Path(out).read_text(encoding="utf-8").splitlines())} if Path(out).exists() else set()
    notes, right = what_the_contract_says(), answers()
    cases = [("contract text", case, "nothing changed", question) for case in ("without", "with") for question in right] + [("changed file", change, change, NOVEMBER) for change in CHANGES]
    with tempfile.TemporaryDirectory() as folder, open(out, "a", encoding="utf-8") as file:
        for round_ in range(1, rounds + 1):
            model = ChatOllama(model=name, temperature=0.2, seed=round_, reasoning=False, num_ctx=8192, num_predict=600)
            for test, case, change, question in cases:
                if (test, case, question, round_) in done:
                    continue
                path = Path(folder) / "sales.csv"
                write(change, path)
                con = open_file(path)
                answer, sql = ask(model, question, con, None if case == "without" else notes)
                con.close()
                row = dict(test=test, case=case, question=question, round=round_, answer=str(answer), right=is_right(answer, right[question]), sql=sql)
                file.write(json.dumps(row) + "\n")
                file.flush()
                print(round_, test, "|", case, "|", question, "|", row["answer"][:90], row["right"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--model", default="shop-test")
    parser.add_argument("--out", default="replies.jsonl")
    options = parser.parse_args()
    main(options.rounds, options.model, options.out)
