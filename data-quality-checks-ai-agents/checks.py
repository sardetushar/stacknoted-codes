"""Nine checks. Each query returns the month and shop of whatever is wrong, so we know which answers it touches.

An empty month or shop means "could be any". If the date or shop itself is what's wrong, don't trust it to say where the problem is."""
from dataclasses import dataclass

MONTH = "strftime(placed_at AT TIME ZONE 'Europe/London', '%Y-%m')"
TODAY = "DATE '2026-12-12'"  # The data should be complete up to yesterday.


@dataclass(frozen=True)
class Check:
    says: str
    touches: frozenset  # which kinds of data an answer has to use to be affected
    query: str


def check(says, touches, query):
    return Check(says, frozenset(touches.split()), query)


CHECKS = [
    check("Some payments appear twice", "payments",
          f"SELECT DISTINCT {MONTH}, shop FROM orders JOIN (SELECT order_id FROM payments GROUP BY order_id, amount HAVING count(*) > 1) USING (order_id)"),
    check("There is a day with no orders", "orders payments refunds",
          f"""SELECT DISTINCT strftime(day, '%Y-%m'), NULL FROM generate_series(DATE '2026-09-28', {TODAY} - 1, INTERVAL 1 DAY) AS days(day)
              WHERE day::DATE NOT IN (SELECT (placed_at AT TIME ZONE 'Europe/London')::DATE FROM orders)"""),
    check("A shop has sent nothing for two days", "orders payments refunds",
          f"""SELECT DISTINCT strftime(day, '%Y-%m'), shop FROM (SELECT shop, max((placed_at AT TIME ZONE 'Europe/London')::DATE) AS last FROM orders WHERE placed_at < {TODAY} GROUP BY shop),
              generate_series(last + 1, {TODAY} - 1, INTERVAL 1 DAY) AS days(day) WHERE last < {TODAY} - 2"""),
    check("A payment is far above our dearest order", "payments", f"SELECT DISTINCT {MONTH}, shop FROM orders JOIN payments USING (order_id) WHERE amount > 1500"),
    check("A month has no refunds at all", "refunds", f"SELECT {MONTH} AS month, NULL FROM orders LEFT JOIN refunds USING (order_id) GROUP BY month HAVING count(*) > 100 AND count(refund_id) = 0"),
    check("The staff test flag is empty", "orders payments refunds", f"SELECT DISTINCT {MONTH}, shop FROM orders WHERE is_test IS NULL"),
    check("A currency has no exchange rate", "payments refunds", f"SELECT DISTINCT {MONTH}, shop FROM orders WHERE currency NOT IN (SELECT currency FROM fx)"),
    check("Some payments have no order", "orders payments refunds", "SELECT DISTINCT NULL, NULL FROM payments WHERE order_id NOT IN (SELECT order_id FROM orders)"),
    check("Some orders are dated in the future", "orders payments refunds", f"SELECT DISTINCT NULL, NULL FROM orders WHERE placed_at >= {TODAY}"),
]


def failures(con):
    """Every check that failed, with the (month, shop) pairs it touches."""
    found = ((c, set(con.execute(c.query).fetchall())) for c in CHECKS)
    return [(c, places) for c, places in found if places]
