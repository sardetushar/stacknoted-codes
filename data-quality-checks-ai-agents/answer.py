"""Work out a number, then decide whether the failed checks matter for it."""
from dataclasses import dataclass

USES = {"revenue": "payments refunds", "orders": "orders", "refunds": "refunds", "average order": "payments refunds", "cancelled orders": "orders", "largest payment": "payments"}
REAL = "status = 'paid' AND NOT coalesce(is_test, false)"
SQL = {
    "revenue": "SELECT sum((paid - back) * to_gbp) FROM picked WHERE " + REAL,
    "orders": "SELECT count(*) FROM picked WHERE " + REAL,
    "refunds": "SELECT sum(back * to_gbp) FROM picked WHERE " + REAL,
    "average order": "SELECT avg((paid - back) * to_gbp) FROM picked WHERE " + REAL,
    "cancelled orders": "SELECT count(*) FROM picked WHERE status = 'cancelled'",
    "largest payment": "SELECT max(largest * to_gbp) FROM picked WHERE " + REAL,
}


@dataclass(frozen=True)
class Question:
    metric: str
    months: tuple
    shop: str = "all"


def number(con, q):
    picked = """WITH p AS (SELECT order_id, sum(amount) AS paid, max(amount) AS largest FROM payments GROUP BY 1), r AS (SELECT order_id, sum(amount) AS back FROM refunds GROUP BY 1),
        picked AS (SELECT status, is_test, coalesce(to_gbp, 0) AS to_gbp, coalesce(paid, 0) AS paid, coalesce(largest, 0) AS largest, coalesce(back, 0) AS back
                   FROM orders LEFT JOIN p USING (order_id) LEFT JOIN r USING (order_id) LEFT JOIN fx USING (currency)
                   WHERE list_contains(?, strftime(placed_at AT TIME ZONE 'Europe/London', '%Y-%m')) AND (? = 'all' OR shop = ?)) """
    value = con.execute(picked + SQL[q.metric], [list(q.months), q.shop, q.shop]).fetchone()[0]
    return round(float(value or 0), 2)


def matters(q, check, places):
    """Does this failed check touch the data behind this question?"""
    if not check.touches & set(USES[q.metric].split()):
        return False
    return any((month is None or month in q.months) and (shop is None or q.shop in ("all", shop)) for month, shop in places)


def decide(q, failed):
    """stop: the problem is in the data behind this answer. note: something failed, but not there. answer: all checks passed."""
    if any(matters(q, *one) for one in failed):
        return "stop"
    return "note" if failed else "answer"
