"""The file each shop sends at night. It holds every order so far, one line each. Some nights something is wrong with it."""
import csv
from collections import defaultdict
from datetime import datetime, timezone

from shop import make_rows

SHOPS = ("London", "Berlin")
YESTERDAY, TONIGHT = datetime(2026, 12, 11, tzinfo=timezone.utc), datetime(2026, 12, 12, tzinfo=timezone.utc)


def lines(shop, before):
    """Orders with payments and refunds already added up, in the shop's own currency."""
    orders, _, payments, refunds = make_rows()
    amount = defaultdict(float)
    for rows, sign in ((payments, 1), (refunds, -1)):
        for _, order, money in rows:
            amount[order] += sign * money
    return [dict(order_id=i, placed_at=placed, status=status, amount=round(amount[i], 2), is_test=test, customer_email=email)
            for i, name, email, placed, status, _, test in orders if name == shop and placed < before]


def new_column(rows):
    """The amount column is gone. Two new ones have taken its place."""
    return [{k: v for k, v in row.items() if k != "amount"} | dict(net_amount=row["amount"], gross_amount=round(row["amount"] * 1.2, 2)) for row in rows]


def stops_early(rows):
    """The file arrives, but its last order is from 6 December."""
    return [row for row in rows if f"{row['placed_at']:%m-%d}" <= "12-06"]


def one_row_in_cents(rows):
    """One November order arrives in cents."""
    hit = next(row["order_id"] for row in rows if f"{row['placed_at']:%m}" == "11" and row["status"] == "paid" and not row["is_test"] and row["amount"] == 45)
    return [row | dict(amount=row["amount"] * 100) if row["order_id"] == hit else row for row in rows]


def a_day_too_low(rows):
    """The amounts for one day in November are 10% too low."""
    return [row | dict(amount=round(row["amount"] * 0.9, 2)) if f"{row['placed_at']:%m-%d}" == "11-20" else row for row in rows]


def write_night(folder, before, berlin=None):
    """Write both shops' files. 'berlin' is one of the functions above, and changes Berlin's file."""
    folder.mkdir()
    for shop in SHOPS:
        rows = lines(shop, before)
        if berlin and shop == "Berlin":
            rows = berlin(rows)
        with open(folder / f"{shop}.csv", "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, rows[0])
            writer.writeheader()
            writer.writerows(row | dict(placed_at=f"{row['placed_at']:%Y-%m-%d %H:%M:%S}") for row in rows)
