"""The right answer to each question, worked out in plain Python for whichever shop it is given."""
from collections import Counter, defaultdict

from shop import month

RATE = {"GBP": 1.0, "EUR": 0.85}
OCT, NOV = "2026-10", "2026-11"
NAMES = {OCT: "October", NOV: "November"}


class Books:
    def __init__(self, rows):
        orders, items, payments, refunds = rows
        paid, back, self.items, largest = defaultdict(float), defaultdict(float), defaultdict(set), defaultdict(float)
        for _, order, amount in payments:
            paid[order] += amount
            largest[order] = max(largest[order], amount)
        for _, order, amount in refunds:
            back[order] += amount
        for order, sku in items:
            self.items[order].add(sku)
        self.rows = [dict(id=i, shop=shop, email=email, month=month(placed), status=status, test=test, paid=paid[i] * RATE[cur],
                          back=back[i] * RATE[cur], largest=largest[i] * RATE[cur]) for i, shop, email, placed, status, cur, test in orders]

    def counted(self, *months, shop=None):
        return [r for r in self.rows if r["month"] in months and r["status"] == "paid" and not r["test"] and shop in (None, r["shop"])]

    def revenue(self, *months, shop=None):
        return sum(r["paid"] - r["back"] for r in self.counted(*months, shop=shop))

    def average(self, *months, shop=None):
        return self.revenue(*months, shop=shop) / len(self.counted(*months, shop=shop))


def answers(rows):
    b = Books(rows)
    november = [r for r in b.rows if r["month"] == NOV]
    return {
        "What was our revenue in November 2026?": b.revenue(NOV),
        "What was our revenue in October 2026?": b.revenue(OCT),
        "What were our sales last month?": b.revenue(NOV),
        "How much revenue did the Berlin shop make in November 2026?": b.revenue(NOV, shop="Berlin"),
        "How much revenue did the London shop make in October 2026?": b.revenue(OCT, shop="London"),
        "What was our total revenue for October and November 2026 together?": b.revenue(OCT, NOV),
        "How many orders did we have in November 2026?": len(b.counted(NOV)),
        "How many orders did the Berlin shop have in October 2026?": len(b.counted(OCT, shop="Berlin")),
        "How much money did we refund on orders from November 2026?": sum(r["back"] for r in b.counted(NOV)),
        "What was our average order value in November 2026?": b.average(NOV),
        "Which shop had the higher average order value in October 2026, London or Berlin?": max(("London", "Berlin"), key=lambda s: b.average(OCT, shop=s)),
        "Which month had more revenue, October or November 2026?": NAMES[max((OCT, NOV), key=b.revenue)],
        "How many orders were cancelled in November 2026?": sum(r["status"] == "cancelled" for r in november),
        "How many staff test orders were placed in November 2026?": sum(r["test"] for r in november),
        "How much did customers pay us in November 2026 before any refunds, in pounds, leaving out cancelled orders and staff tests?": sum(r["paid"] for r in b.counted(NOV)),
        "How many different customers placed a paid order in November 2026, leaving out staff tests?": len({r["email"] for r in b.counted(NOV)}),
        "Which product was in the most paid orders in November 2026, leaving out staff tests?": Counter(s for r in b.counted(NOV) for s in sorted(b.items[r["id"]])).most_common(1)[0][0],
        "What was the largest single payment in November 2026, in pounds, leaving out cancelled orders and staff tests?": max(r["largest"] for r in b.counted(NOV)),
    }
