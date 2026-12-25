"""A made-up shop with about 500 orders. The script always makes the same ones."""
import random
from datetime import datetime, timedelta, timezone

PRICES = {"mug": 12, "lamp": 45, "rug": 80, "chair": 120, "desk": 260}


def make_rows(seed=7):
    rng = random.Random(seed)
    start = datetime(2026, 9, 28, tzinfo=timezone.utc)
    times = [start + timedelta(minutes=rng.randrange(75 * 24 * 60)) for _ in range(480)]
    # London was an hour ahead of UTC until 25 October, so these belong to October there and September in UTC.
    times += [datetime(2026, 9, 30, 23, m, tzinfo=timezone.utc) for m in (5, 20, 35, 50)]
    orders, items, payments, refunds = [], [], [], []
    for order_id, placed in enumerate(sorted(times), 1):
        shop = "London" if rng.random() < 0.6 else "Berlin"
        test = rng.random() < 0.04
        status = "cancelled" if not test and rng.random() < 0.12 else "paid"
        email = "staff@example.com" if test else f"customer{rng.randrange(1, 260)}@example.com"
        orders.append((order_id, shop, email, placed, status, "GBP" if shop == "London" else "EUR", test))
        basket = rng.sample(list(PRICES), rng.choice((1, 1, 2, 2, 3)))
        items += [(order_id, sku) for sku in basket]
        total = 999 if test else sum(PRICES[sku] for sku in basket)
        parts = [total] if rng.random() < 0.85 else [round(total * 0.25, 2), total - round(total * 0.25, 2)]
        payments += [(len(payments) + i, order_id, amount) for i, amount in enumerate(parts, 1)]
        if status == "paid" and not test and rng.random() < 0.15:
            back = [round(total * 0.2, 2)] * rng.choice((1, 1, 2))
            refunds += [(len(refunds) + i, order_id, amount) for i, amount in enumerate(back, 1)]
    return orders, items, payments, refunds
