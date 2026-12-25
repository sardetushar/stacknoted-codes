import pytest

from grade import grade, load, matches
from questions import answers
from shop import EVERY_GROUP, TRAPS, by_hand, make_rows, month

REVENUE = "What was our revenue in November 2026?"
# Written by hand, so the tests don't depend on what the model wrote.
GOOD = """WITH p AS (SELECT order_id, sum(amount) AS paid FROM payments GROUP BY 1), r AS (SELECT order_id, sum(amount) AS back FROM refunds GROUP BY 1)
SELECT sum((paid - coalesce(back, 0)) * to_gbp) FROM orders JOIN p USING (order_id) LEFT JOIN r USING (order_id) JOIN fx USING (currency)
WHERE status = 'paid' AND NOT is_test AND strftime(placed_at AT TIME ZONE 'Europe/London', '%Y-%m') = '2026-11'"""
FORGETS_EVERYTHING = "SELECT sum(amount) FROM payments JOIN orders USING (order_id) WHERE placed_at >= '2026-11-01' AND placed_at < '2026-12-01'"


def ask(sql, rows, question=REVENUE):
    return grade([dict(question=question, sql=sql)], rows)[0]


@pytest.mark.parametrize("trap", TRAPS)
def test_a_missing_trap_really_is_missing_and_nothing_else_changes(trap):
    full, less = make_rows(), make_rows([t for t in TRAPS if t != trap])
    orders, items, payments, refunds = less
    gone = {
        "refunds": not refunds, "cancelled orders": all(o[4] == "paid" for o in orders), "staff tests": not any(o[6] for o in orders),
        "two currencies": {o[5] for o in orders} == {"GBP"}, "several items": len(items) == len(orders), "split payments": len(payments) == len(orders),
        "orders near midnight": all(month(o[3]) == f"{o[3]:%Y-%m}" for o in orders), "other months": {month(o[3]) for o in orders} == {"2026-10", "2026-11"}}
    assert gone[trap]
    kept = {o[0]: o for o in orders}
    assert all(o[:4] == kept[o[0]][:4] for o in full[0] if o[0] in kept)


def test_the_tidy_shop_hides_a_query_that_forgets_every_rule():
    assert ask(FORGETS_EVERYTHING, make_rows(())) and not ask(FORGETS_EVERYTHING, make_rows()) and not ask(FORGETS_EVERYTHING, by_hand())


@pytest.mark.parametrize("rows", [make_rows(()), by_hand(), by_hand(EVERY_GROUP), *(make_rows(seed=s) for s in (7, 100, 101))], ids=["tidy", "13", "22", "seed 7", "seed 100", "seed 101"])
def test_a_correct_query_passes_on_every_shop(rows):
    assert ask(GOOD, rows)


@pytest.mark.parametrize("rows", [make_rows(), by_hand(), by_hand(EVERY_GROUP)], ids=["full", "13", "22"])
def test_no_shop_has_a_tie_for_first_place(rows):
    from collections import Counter
    from questions import NOV, OCT, Books
    b = Books(rows)
    top = Counter(sku for r in b.counted(NOV) for sku in b.items[r["id"]]).most_common(2)
    assert top[0][1] > top[1][1] and b.revenue(OCT) != b.revenue(NOV) and b.average(OCT, shop="London") != b.average(OCT, shop="Berlin")


def test_by_hand_answers_match_a_sum_on_paper():
    a = answers(by_hand())
    # November: 130 - 40, then 200 - 60 and 90 in euros at 0.85, then 50.
    assert round(a[REVENUE], 2) == round(90 + 140 * .85 + 90 * .85 + 50, 2) == 335.5
    assert a["How many orders did we have in November 2026?"] == 4


def test_the_larger_hand_made_set_has_every_trap_in_both_shops():
    for shop in ("London", "Berlin"):
        mine = [row for row in EVERY_GROUP if row[1] == shop]
        for name in ("2026-10", "2026-11"):
            rows = [row for row in mine if row[3].startswith(name)]
            assert any(row[4] == "cancelled" for row in rows) and any(row[5] for row in rows)
            assert any(len(row[6]) > 1 and len(row[7]) > 1 and len(row[8]) > 1 for row in rows)
        assert {row[3][:7] for row in mine} == {"2026-09", "2026-10", "2026-11", "2026-12"}
        assert any(row[3].startswith("2026-09-30 23") for row in mine)


@pytest.mark.parametrize("sql", ["SELECT nope", "SELECT 1 WHERE false", "SELECT unnest([1, 2])", "SELECT content FROM read_text('shop.py')"])
def test_a_broken_or_unsafe_query_is_not_a_pass(sql):
    assert not ask(sql, by_hand())


def test_matching():
    assert matches("27297.59", 27297.594) and not matches("27298", 27297.594) and matches("2026-11-01 00:00:00", "November") and not matches(None, 5)


def test_every_saved_query_has_a_question_we_can_answer():
    assert {q["question"] for q in load()} <= set(answers(by_hand()))
