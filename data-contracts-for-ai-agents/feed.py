"""The file the checkout team sends every night, and seven ways it could change without warning."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

from shop import make_rows

RATE = {"GBP": 1.0, "EUR": 0.85}


def usual():
    """One row per order: what the customer paid, in pounds, after refunds."""
    orders, _, payments, refunds = make_rows()
    kept = defaultdict(float)
    for _, order, amount in payments:
        kept[order] += amount
    for _, order, amount in refunds:
        kept[order] -= amount
    return [dict(order_id=i, shop=shop, placed_at=f"{placed:%Y-%m-%d %H:%M:%S}", status=status, amount=round(kept[i] * RATE[currency], 2), is_test=str(test).lower())
            for i, shop, _, placed, status, currency, test in orders]


def renamed(rows):
    return [{("total" if name == "amount" else name): value for name, value in row.items()} for row in rows]


def in_pence(rows):
    return [row | dict(amount=round(row["amount"] * 100)) for row in rows]


def with_tax(rows):
    """Same column, same unit, but 20% tax is now included."""
    return [row | dict(amount=round(row["amount"] * 1.2, 2)) for row in rows]


def with_tax_from_november(rows):
    """The same change, but only for orders placed since 1 November."""
    return [new if row["placed_at"] >= "2026-11-01" else row for row, new in zip(rows, with_tax(rows))]


def new_status(rows):
    """Orders that used to be 'paid' are split into 'paid' and 'shipped'."""
    return [row | dict(status="shipped") if row["status"] == "paid" and row["order_id"] % 3 else row for row in rows]


def sent_twice(rows):
    return rows + rows[-150:]


def one_shop(rows):
    return [row for row in rows if row["shop"] == "London"]


CHANGES = {"nothing changed": lambda rows: rows, "column renamed": renamed, "pounds became pence": in_pence, "tax now included": with_tax,
           "tax included from November": with_tax_from_november, "new status": new_status, "orders sent twice": sent_twice, "Berlin missing": one_shop}


def write(change, path):
    rows = CHANGES[change](usual())
    with open(path, "w", encoding="utf-8", newline="") as file:
        out = csv.DictWriter(file, rows[0])
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    write(sys.argv[1] if len(sys.argv) > 1 else "nothing changed", Path(__file__).with_name("sales.csv"))
