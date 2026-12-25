"""One made-up shop. Each awkward feature, or trap, can be left out so that only that feature changes."""
import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import duckdb

SCHEMA = """
CREATE TABLE orders(order_id INTEGER PRIMARY KEY, shop VARCHAR, customer_email VARCHAR,
                    placed_at TIMESTAMPTZ, status VARCHAR, currency VARCHAR, is_test BOOLEAN);
CREATE TABLE order_items(order_id INTEGER, sku VARCHAR);
CREATE TABLE payments(payment_id INTEGER PRIMARY KEY, order_id INTEGER, amount DECIMAL(10,2));
CREATE TABLE refunds(refund_id INTEGER PRIMARY KEY, order_id INTEGER, amount DECIMAL(10,2));
CREATE TABLE fx(currency VARCHAR, to_gbp DECIMAL(6,4));
"""
PRICES = {"mug": 12, "lamp": 45, "rug": 80, "chair": 120, "desk": 260}
LONDON = ZoneInfo("Europe/London")
TRAPS = ("refunds", "cancelled orders", "staff tests", "two currencies", "several items", "split payments", "orders near midnight", "other months")


def month(moment, zone=LONDON):
    return f"{moment.astimezone(zone):%Y-%m}"


def make_rows(traps=TRAPS, seed=7, size=480):
    """The random draws never depend on the traps, so two shops with one seed differ only in the traps."""
    rng = random.Random(seed)
    start = datetime(2026, 9, 28, tzinfo=timezone.utc)
    times = [start + timedelta(minutes=rng.randrange(75 * 24 * 60)) for _ in range(size)]
    # London was an hour ahead of UTC until 25 October, so these belong to October there and September in UTC.
    times += [datetime(2026, 9, 30, 23, m, tzinfo=timezone.utc) for m in (5, 20, 35, 50)]
    orders, items, payments, refunds = [], [], [], []
    for order_id, placed in enumerate(sorted(times), 1):
        shop = "London" if rng.random() < 0.6 else "Berlin"
        test = rng.random() < 0.04
        status = "cancelled" if not test and rng.random() < 0.12 else "paid"
        email = "staff@example.com" if test else f"customer{rng.randrange(1, 260)}@example.com"
        basket = rng.sample(list(PRICES), rng.choice((1, 1, 2, 2, 3)))
        total = 999 if test else sum(PRICES[sku] for sku in basket)
        parts = [total] if rng.random() < 0.85 else [round(total * 0.25, 2), total - round(total * 0.25, 2)]
        back = [round(total * 0.2, 2)] * rng.choice((1, 1, 2)) if status == "paid" and not test and rng.random() < 0.15 else []

        if test and "staff tests" not in traps:
            continue
        if "orders near midnight" not in traps and month(placed) != month(placed, timezone.utc):
            continue
        if "other months" not in traps and month(placed) not in ("2026-10", "2026-11"):
            continue
        if "cancelled orders" not in traps:
            status = "paid"
        if "refunds" not in traps:
            back = []
        if "several items" not in traps:
            basket = basket[:1]
        if "split payments" not in traps:
            parts = [total]
        currency = "EUR" if shop == "Berlin" and "two currencies" in traps else "GBP"
        orders.append((order_id, shop, email, placed, status, currency, test))
        items += [(order_id, sku) for sku in basket]
        payments += [(len(payments) + i, order_id, amount) for i, amount in enumerate(parts, 1)]
        refunds += [(len(refunds) + i, order_id, amount) for i, amount in enumerate(back, 1)]
    return orders, items, payments, refunds


# Thirteen orders written by hand, with every trap in them:
# number, shop, customer, placed at (UTC), status, test, items, payments, refunds
BY_HAND = [
    (1, "London", "ana", "2026-10-05 10:00", "paid", False, ["mug", "lamp"], [100], []),
    (2, "London", "bo", "2026-09-30 23:30", "paid", False, ["mug"], [70], []),  # already 1 October in London
    (3, "Berlin", "cy", "2026-10-12 12:00", "paid", False, ["chair"], [60, 180], [40]),
    (4, "London", "dee", "2026-10-20 09:00", "cancelled", False, ["rug"], [55], []),
    (5, "London", "staff", "2026-10-21 09:00", "paid", True, ["desk"], [999], []),
    (6, "London", "ana", "2026-10-31 15:00", "paid", False, ["rug"], [90], []),
    (7, "London", "eli", "2026-11-03 10:00", "paid", False, ["lamp", "rug"], [130], [20, 20]),
    (8, "London", "staff", "2026-11-10 08:00", "paid", True, ["desk"], [999], []),
    (9, "Berlin", "flo", "2026-11-15 12:00", "paid", False, ["lamp", "chair"], [200], [60]),
    (10, "London", "gus", "2026-11-20 09:00", "cancelled", False, ["mug"], [80], []),
    (11, "Berlin", "flo", "2026-11-22 17:00", "paid", False, ["rug"], [90], []),
    (12, "London", "hal", "2026-11-30 23:30", "paid", False, ["mug", "lamp"], [10, 40], []),
    (13, "Berlin", "ida", "2026-12-01 00:20", "paid", False, ["chair"], [120], []),
]


# The same idea, repeated so that both shops have every trap in both months.
EVERY_GROUP = [
    (1, "London", "ana", "2026-09-29 10:00", "paid", False, ["desk"], [67], []),
    (2, "Berlin", "bo", "2026-09-29 11:00", "paid", False, ["desk"], [73], []),
    (3, "London", "cy", "2026-09-30 23:30", "paid", False, ["mug"], [29], []),  # already 1 October in London
    (4, "Berlin", "dee", "2026-09-30 23:40", "paid", False, ["mug"], [37], []),
    (5, "London", "eli", "2026-10-12 10:00", "paid", False, ["mug", "lamp"], [60, 137], [13, 13]),
    (6, "Berlin", "flo", "2026-10-13 10:00", "paid", False, ["mug", "chair"], [100, 211], [17, 17]),
    (7, "London", "gus", "2026-10-14 10:00", "cancelled", False, ["rug"], [71], []),
    (8, "Berlin", "hal", "2026-10-15 10:00", "cancelled", False, ["rug"], [47], []),
    (9, "London", "staff", "2026-10-16 10:00", "paid", True, ["desk"], [999], []),
    (10, "Berlin", "staff", "2026-10-17 10:00", "paid", True, ["desk"], [999], []),
    (11, "London", "eli", "2026-10-31 15:00", "paid", False, ["rug"], [83], []),
    (12, "Berlin", "flo", "2026-10-31 16:00", "paid", False, ["rug"], [59], []),
    (13, "London", "ida", "2026-11-12 10:00", "paid", False, ["lamp", "rug"], [90, 163], [19, 19]),
    (14, "Berlin", "jo", "2026-11-13 10:00", "paid", False, ["lamp", "chair"], [120, 307], [23, 23]),
    (15, "London", "kit", "2026-11-14 10:00", "cancelled", False, ["mug"], [41], []),
    (16, "Berlin", "lou", "2026-11-15 10:00", "cancelled", False, ["mug"], [61], []),
    (17, "London", "staff", "2026-11-16 10:00", "paid", True, ["desk"], [999], []),
    (18, "Berlin", "staff", "2026-11-17 10:00", "paid", True, ["desk"], [999], []),
    (19, "London", "ida", "2026-11-30 23:30", "paid", False, ["lamp"], [53], []),
    (20, "Berlin", "jo", "2026-11-30 23:40", "paid", False, ["mug"], [43], []),
    (21, "London", "max", "2026-12-01 00:20", "paid", False, ["chair"], [31], []),
    (22, "Berlin", "nia", "2026-12-01 00:30", "paid", False, ["chair"], [79], []),
]


def by_hand(written=BY_HAND):
    orders, items, payments, refunds = [], [], [], []
    for number, shop, who, placed, status, test, basket, paid, back in written:
        orders.append((number, shop, f"{who}@example.com", datetime.fromisoformat(placed + "+00:00"), status, "EUR" if shop == "Berlin" else "GBP", test))
        items += [(number, sku) for sku in basket]
        payments += [(len(payments) + i, number, amount) for i, amount in enumerate(paid, 1)]
        refunds += [(len(refunds) + i, number, amount) for i, amount in enumerate(back, 1)]
    return orders, items, payments, refunds


def open_shop(rows):
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.execute("SET threads = 1")  # So a query that leaves a tie open gives the same answer every time.
    con.execute(SCHEMA)
    for table, values in zip(("orders", "order_items", "payments", "refunds"), rows):
        if values:
            con.execute(f"INSERT INTO {table} SELECT {', '.join(['unnest(?)'] * len(values[0]))}", [list(column) for column in zip(*values)])
    con.execute("INSERT INTO fx VALUES ('GBP', 1), ('EUR', 0.85)")
    con.execute("SET enable_external_access = false")  # The queries were written by a model.
    return con
