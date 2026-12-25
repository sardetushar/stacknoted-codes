"""Turn saved replies into the tables used in the guide. python report.py [results.jsonl]"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROUTES = ["SQL, tables only", "SQL, with written rules", "semantic layer"]
OUTCOMES = ["right", "wrong", "declined", "failed"]


def load(name="results.jsonl"):
    return [json.loads(line) for line in Path(__file__).with_name(name).read_text(encoding="utf-8").splitlines()]


def summary(rows):
    table = {}
    for group in ("covered", "not covered"):
        for route in ROUTES:
            table[group, route] = Counter(r["outcome"] for r in rows if (r["group"], r["route"]) == (group, route))
    return table


def by_question(rows):
    table = defaultdict(lambda: defaultdict(Counter))
    for r in rows:
        table[r["group"], r["question"]][r["route"]][r["outcome"]] += 1
    return table


if __name__ == "__main__":
    rows = load(*sys.argv[1:])
    print(f"{len(rows)} replies")
    for (group, route), counts in summary(rows).items():
        total = counts.total()
        print(f"{group:<12} {route:<24} " + "  ".join(f"{o} {counts[o]:>2}" for o in OUTCOMES) + f"  of {total}")
    print()
    for route in ROUTES:
        mine = [r for r in rows if r["route"] == route]
        if mine:
            print(f"{route:<24} tokens in {sum(r['tokens'][0] for r in mine) / len(mine):6.0f}  out {sum(r['tokens'][1] for r in mine) / len(mine):5.0f}  seconds {sum(r['seconds'] for r in mine) / len(mine):5.1f}  second tries {sum(r['attempts'] == 2 for r in mine)}")
    print()
    for (group, question), routes in by_question(rows).items():
        print(f"[{group}] {question}")
        for route in ROUTES:
            print(f"    {route:<24} {dict(routes[route])}")
