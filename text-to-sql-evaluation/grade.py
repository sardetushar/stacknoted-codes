"""Run SQL that a model wrote against different versions of the shop and see which wrong queries get caught."""
import json
from pathlib import Path

from questions import NAMES, answers
from shop import EVERY_GROUP, TRAPS, by_hand, make_rows, open_shop


def load():
    return [json.loads(line) for line in Path(__file__).with_name("queries.jsonl").read_text(encoding="utf-8").splitlines()]


def matches(value, expected):
    if isinstance(expected, str):
        text = str(value).strip().lower()
        return expected.lower() in text or any(month in text and name == expected for month, name in NAMES.items())
    try:
        return abs(float(value or 0) - expected) < 0.011
    except (TypeError, ValueError):
        return False


def grade(queries, rows):
    """True for every query that gives the right answer on this shop."""
    con, right = open_shop(rows), answers(rows)
    result = []
    for q in queries:
        try:
            found = con.execute(q["sql"]).fetchmany(2)
            result.append(len(found) == 1 and any(matches(v, right[q["question"]]) for v in found[0]))
        except Exception:
            result.append(False)
    return result


def measure(queries):
    """Everything the guide reports. Takes about a minute."""
    # A correct query is right everywhere, so one wrong answer on any of these thirteen shops is enough.
    everywhere = [make_rows(), *(make_rows(seed=seed) for seed in range(100, 110)), by_hand(), by_hand(EVERY_GROUP)]
    good = [all(row) for row in zip(*(grade(queries, rows) for rows in everywhere))]
    wrong, right = ([q for q, ok in zip(queries, good) if ok is wanted] for wanted in (False, True))
    count = lambda some, rows: sum(grade(some, rows))
    tried = {"tidy shop": make_rows(()), "13 orders": by_hand(), "22 orders": by_hand(EVERY_GROUP), "full shop": make_rows()}
    slipped = {name: [q for q, ok in zip(wrong, grade(wrong, rows)) if ok] for name, rows in tried.items()}
    sizes = {}
    for size in (25, 50, 100, 200, 480):
        shops = [grade(wrong, make_rows(seed=seed, size=size)) for seed in range(200, 220)]
        both = [sum(ok and q in slipped["22 orders"] for q, ok in zip(wrong, shop)) for shop in shops]
        alone = [sum(shop) for shop in shops]
        sizes[size + 4] = dict(average=sum(alone) / 20, worst=max(alone), worst_with_22=max(both))
    return dict(
        wrong=wrong, right=right, slipped=slipped, sizes=sizes,
        caught_by_adding={trap: len(wrong) - count(wrong, make_rows((trap,))) for trap in TRAPS},
        missed_without={trap: count(wrong, make_rows([t for t in TRAPS if t != trap])) for trap in TRAPS})


if __name__ == "__main__":
    m = measure(load())
    total, good = len(m["wrong"]), len(m["right"])
    print(f"{total + good} different queries that ran: {good} right on all thirteen shops and {total} wrong on at least one\n")
    for name, queries in m["slipped"].items():
        new = [q for q in m["wrong"] if not q["read_first"]]
        print(f"{name}: {len(queries)} of {total} wrong queries pass. "
              f"Of the {len(new)} wrong ones we hadn't read when we wrote the orders, {sum(not q['read_first'] for q in queries)} pass")
        for q in queries if name != "tidy shop" else ():
            print(f"    {q['question']}\n      {' '.join(q['sql'].split())[:400]}")
    print("\none trap                 caught when it is the only one   passes when it is the only one missing")
    for trap in TRAPS:
        print(f"  {trap:<22}{m['caught_by_adding'][trap]:>15}{m['missed_without'][trap]:>35}")
    print("\nrandom orders, twenty shops of each size: wrong queries that pass")
    for size, row in m["sizes"].items():
        print(f"  {size:>3} orders: {row['average']:.1f} on average, {row['worst']} in the worst shop, {row['worst_with_22']} in the worst shop when the 22 orders run too")
