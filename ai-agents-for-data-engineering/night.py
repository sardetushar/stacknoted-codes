"""The shop's warehouse on the night the file changed. Ten weeks of sales, and a file with the most recent orders."""
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

FIRST, TONIGHT = date(2026, 10, 1), date(2026, 12, 11)
PRICES = (12, 45, 80, 120, 260)
TAX = 0.2


def orders(seed=11):
    """Between 8 and 14 orders a day for each shop. Amounts are in pounds, without tax."""
    rng, rows = random.Random(seed), []
    for day in range((TONIGHT - FIRST).days + 1):
        for shop in ("London", "Berlin"):
            for _ in range(rng.randint(8, 14)):
                placed = datetime.combine(FIRST + timedelta(days=day), datetime.min.time()) + timedelta(minutes=rng.randrange(24 * 60))
                status = "cancelled" if rng.random() < 0.1 else "paid"
                rows.append((shop, placed, status, float(sum(rng.sample(PRICES, rng.choice((1, 1, 2)))))))
    return [(number, *row) for number, row in enumerate(sorted(rows, key=lambda r: r[1]), 1)]


def make(path, days=14):
    """'sales' is what last night's run left behind. 'sales_file' arrived tonight with the last few days in it, and its amount column has become two."""
    rows = orders()
    known = [r for r in rows if r[2].date() < TONIGHT]
    file = [(*r[:4], r[4], round(r[4] * (1 + TAX), 2)) for r in rows if r[2].date() > TONIGHT - timedelta(days=days)]
    with duckdb.connect(str(path)) as con:
        con.execute("CREATE TABLE sales(order_id INTEGER, shop VARCHAR, placed_at TIMESTAMP, status VARCHAR, amount DOUBLE)")
        con.execute("CREATE TABLE sales_file(order_id INTEGER, shop VARCHAR, placed_at TIMESTAMP, status VARCHAR, net_amount DOUBLE, gross_amount DOUBLE)")
        con.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?)", known)
        con.executemany("INSERT INTO sales_file VALUES (?, ?, ?, ?, ?, ?)", file)
    return Path(path)


def should_be():
    """Order number and amount for every order, as a correct fix leaves them."""
    return {number: amount for number, *_, amount in orders()}
