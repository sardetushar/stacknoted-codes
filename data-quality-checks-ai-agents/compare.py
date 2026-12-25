"""Fifteen questions on ten damaged loads, with three rules for what a failed check should do."""
from collections import Counter

from answer import Question, decide, number
from checks import failures
from faults import FAULTS, damaged
from shop import open_shop

OCT, NOV, DEC = "2026-10", "2026-11", "2026-12"
QUESTIONS = [
    Question("revenue", (OCT,)), Question("revenue", (NOV,)), Question("revenue", (DEC,)), Question("revenue", (OCT, NOV)), Question("revenue", (NOV,), "Berlin"), Question("revenue", (NOV,), "London"),
    Question("orders", (NOV,)), Question("orders", (OCT,), "Berlin"), Question("orders", (DEC,), "London"), Question("refunds", (OCT,)), Question("refunds", (NOV,)),
    Question("average order", (NOV,)), Question("average order", (OCT,), "London"), Question("cancelled orders", (NOV,)), Question("largest payment", (OCT,)),
]
RULES = {
    "carry on": lambda q, failed: "answer",
    "stop everything": lambda q, failed: "stop" if failed else "answer",
    "stop what it touches": decide,
}


def rows():
    clean = open_shop()
    right = {q: number(clean, q) for q in QUESTIONS}
    for fault in FAULTS:
        con = open_shop(damaged(fault))
        failed = failures(con)
        for q in QUESTIONS:
            value = number(con, q)
            yield dict(fault=fault, question=q, value=value, right=right[q], damaged=abs(value - right[q]) > 0.005, failed=[c.says for c, _ in failed], **{rule: act(q, failed) for rule, act in RULES.items()})


if __name__ == "__main__":
    table = list(rows())
    print(f"{len(table)} answers, {sum(r['damaged'] for r in table)} of them wrong because of the fault\n")
    print(f"{'':<30}{'wrong answers':>14}  " + "".join(f"{rule:>24}" for rule in RULES))
    print(f"{'':<44}  " + "wrong given / right held".rjust(24) * 3)
    for fault in FAULTS:
        mine = [r for r in table if r["fault"] == fault]
        print(f"{fault:<30}{sum(r['damaged'] for r in mine):>14}  " + "".join(f"{sum(r['damaged'] and r[rule] != 'stop' for r in mine):>18} / {sum(not r['damaged'] and r[rule] == 'stop' for r in mine):<3}" for rule in RULES))
        print(f"    failed: {', '.join(mine[0]['failed']) or 'nothing'}")
    print()
    for rule in RULES:
        count = Counter(("wrong " if r["damaged"] else "right ") + r[rule] for r in table)
        print(f"{rule:<24}{dict(count)}")
