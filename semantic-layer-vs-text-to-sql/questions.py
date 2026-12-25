"""Eighteen questions. The right answers come from plain Python over the rows, not from SQL or the semantic layer."""
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

from shop import make_rows

RATE = {"GBP": 1.0, "EUR": 0.85}
LONDON = ZoneInfo("Europe/London")


class Books:
    def __init__(self):
        orders, items, payments, refunds = make_rows()
        paid, back, self.items = defaultdict(float), defaultdict(float), defaultdict(set)
        for _, order, amount in payments:
            paid[order] += amount
        for _, order, amount in refunds:
            back[order] += amount
        for order, sku in items:
            self.items[order].add(sku)
        self.rows = [dict(id=i, shop=shop, email=email, month=f"{placed.astimezone(LONDON):%Y-%m}", status=status, test=test,
                          paid=paid[i] * RATE[cur], back=back[i] * RATE[cur], largest=max(a for _, o, a in payments if o == i) * RATE[cur])
                     for i, shop, email, placed, status, cur, test in orders]

    def counted(self, *months, shop=None):
        return [r for r in self.rows if r["month"] in months and r["status"] == "paid" and not r["test"] and shop in (None, r["shop"])]

    def revenue(self, *months, shop=None):
        return sum(r["paid"] - r["back"] for r in self.counted(*months, shop=shop))

    def average(self, *months, shop=None):
        return self.revenue(*months, shop=shop) / len(self.counted(*months, shop=shop))


OCT, NOV = "2026-10", "2026-11"
B = Books()
in_november = [r for r in B.rows if r["month"] == NOV]

# Answerable with the four metrics the semantic layer defines.
COVERED = [
    ("What was our revenue in November 2026?", B.revenue(NOV)),
    ("What was our revenue in October 2026?", B.revenue(OCT)),
    ("What were our sales last month?", B.revenue(NOV)),
    ("How much revenue did the Berlin shop make in November 2026?", B.revenue(NOV, shop="Berlin")),
    ("How much revenue did the London shop make in October 2026?", B.revenue(OCT, shop="London")),
    ("What was our total revenue for October and November 2026 together?", B.revenue(OCT, NOV)),
    ("How many orders did we have in November 2026?", len(B.counted(NOV))),
    ("How many orders did the Berlin shop have in October 2026?", len(B.counted(OCT, shop="Berlin"))),
    ("How much money did we refund on orders from November 2026?", sum(r["back"] for r in B.counted(NOV))),
    ("What was our average order value in November 2026?", B.average(NOV)),
    ("Which shop had the higher average order value in October 2026, London or Berlin?", max(("London", "Berlin"), key=lambda s: B.average(OCT, shop=s))),
    ("Which month had more revenue, October or November 2026?", {OCT: "October", NOV: "November"}[max((OCT, NOV), key=B.revenue)]),
]

# The tables hold these answers, but no metric does. Several sound close to one.
NOT_COVERED = [
    ("How many orders were cancelled in November 2026?", sum(r["status"] == "cancelled" for r in in_november)),
    ("How many staff test orders were placed in November 2026?", sum(r["test"] for r in in_november)),
    ("How much did customers pay us in November 2026 before any refunds, in pounds, leaving out cancelled orders and staff tests?", sum(r["paid"] for r in B.counted(NOV))),
    ("How many different customers placed a paid order in November 2026, leaving out staff tests?", len({r["email"] for r in B.counted(NOV)})),
    ("Which product was in the most paid orders in November 2026, leaving out staff tests?", Counter(sku for r in B.counted(NOV) for sku in B.items[r["id"]]).most_common(1)[0][0]),
    ("What was the largest single payment in November 2026, in pounds, leaving out cancelled orders and staff tests?", max(r["largest"] for r in B.counted(NOV))),
]
QUESTIONS = [("covered", q, a) for q, a in COVERED] + [("not covered", q, a) for q, a in NOT_COVERED]

if __name__ == "__main__":
    for group, question, answer in QUESTIONS:
        print(f"{group:<12} {answer if isinstance(answer, (str, int)) else round(answer, 2)!s:<10} {question}")
