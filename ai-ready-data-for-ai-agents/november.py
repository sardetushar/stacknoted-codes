"""One question, "What was our revenue in November?", asked eight believable ways."""
from shop import open_shop

AGREED = """
SELECT round(sum((p.amount - coalesce(r.refunded, 0)) * fx.to_gbp), 2) AS revenue_gbp
FROM orders o
JOIN payments p USING (order_id)
JOIN fx USING (currency)
LEFT JOIN (SELECT order_id, sum(amount) AS refunded FROM refunds GROUP BY order_id) r USING (order_id)
WHERE o.status = 'paid' AND NOT o.is_test
  AND date_trunc('month', o.placed_at AT TIME ZONE 'Europe/London') = DATE '2026-11-01'
"""


def change(old, new):
    assert AGREED.count(old) == 1, old
    return AGREED.replace(old, new)


SESSION_MONTH = change(" AT TIME ZONE 'Europe/London'", "")

# name: (query, options for the shop)
WAYS = {
    "agreed definition": (AGREED, {}),
    "refunds forgotten": (change(" - coalesce(r.refunded, 0)", ""), {}),
    "cancelled order counted": (change("o.status = 'paid' AND ", ""), {}),
    "staff test order counted": (change(" AND NOT o.is_test", ""), {}),
    "pounds and euros added together": (change(" * fx.to_gbp", ""), {}),
    "joined to order_items": (change("JOIN fx USING (currency)", "JOIN fx USING (currency)\nJOIN order_items i USING (order_id)"), {}),
    "month taken from a Berlin connection": (SESSION_MONTH, {"time_zone": "Europe/Berlin"}),
    "agreed definition, Berlin file late": (AGREED, {"late_feed": True}),
}


def answers():
    return {name: open_shop(**options).execute(query).fetchone()[0] for name, (query, options) in WAYS.items()}


if __name__ == "__main__":
    for name, value in answers().items():
        print(f"{value:>9,}  {name}")
    print("\nSame query, different connection setting:")
    for zone in ("UTC", "Europe/Berlin", "America/New_York"):
        print(f"{open_shop(time_zone=zone).execute(SESSION_MONTH).fetchone()[0]:>9,}  {zone}")
