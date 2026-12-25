"""Six answers over two weeks, then the question: where did this number come from?"""
import tempfile
from pathlib import Path

from receipt import answer, load_receipts
from store import build, load_on
from trace import also_wrong, pieces, replay, source_rows

PER_ORDER = """WITH paid AS (SELECT order_id, sum(amount) AS paid FROM payments GROUP BY order_id),
back AS (SELECT order_id, sum(amount) AS back FROM refunds GROUP BY order_id)
SELECT {total}
FROM orders JOIN paid USING (order_id) LEFT JOIN back USING (order_id) JOIN fx USING (currency)
WHERE status = 'paid' AND NOT is_test AND {where}"""
REVENUE, ORDERS = "sum((paid - coalesce(back, 0)) * to_gbp) AS revenue", "count(*) AS orders"
MONTH = "strftime(placed_at AT TIME ZONE 'Europe/London', '%Y-%m') = '{}'"
ASKED = [
    ("2026-11-02", "What was our revenue in October 2026?", REVENUE, MONTH.format("2026-10")),
    ("2026-12-01", "What was our revenue in November 2026?", REVENUE, MONTH.format("2026-11")),
    ("2026-12-01", "How many orders did we have in November 2026?", ORDERS, MONTH.format("2026-11")),
    ("2026-12-02", "How much revenue did Berlin make in November 2026?", REVENUE, MONTH.format("2026-11") + " AND shop = 'Berlin'"),
    ("2026-12-02", "How much revenue did London make in November 2026?", REVENUE, MONTH.format("2026-11") + " AND shop = 'London'"),
    ("2026-12-15", "What was our revenue in November 2026?", REVENUE, MONTH.format("2026-11")),
]


def two_weeks(folder):
    con, wrong = build()
    path = Path(folder) / "receipts.jsonl"
    for day, question, total, where in ASKED:
        answer(con, question, PER_ORDER.format(total=total, where=where), load_on(con, day), day, path)
    return con, wrong, load_receipts(path)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        con, _, receipts = two_weeks(folder)
    for r in receipts:
        print(r["id"], r["asked"], f"load {r['load']}", f"{float(r['value']):>10,.2f}", r["question"])
    mine = receipts[1]
    print("\ncolumns:", mine["columns"])
    print("run again on the same data:", f"{replay(con, mine):,.2f}")
    print("\nlargest shares:")
    top = pieces(con, mine)
    for order, share in top[:4]:
        print(f"  order {order:<5}{share:>10,.2f}")
    print(f"  ... {len(top) - 4} more orders\n\nrows behind order {top[0][0]}:")
    for row in source_rows(con, mine, top[0][0]):
        print("  ", *row)
    print("\nother answers that used that row before it was corrected:")
    for row in also_wrong(con, receipts, top[0][0]):
        print("  ", row[0], row[1], f"{row[2]:,.2f} instead of {row[3]:,.2f}")
