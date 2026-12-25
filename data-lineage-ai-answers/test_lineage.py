import json

import pytest
from openlineage.client.serde import Serde

from agent_tool import sales_tool
from demo import MONTH, ORDERS, PER_ORDER, REVENUE, two_weeks
from event import event
from missing import cases
from receipt import columns
from store import build, load_on, look_at
from trace import also_wrong, pieces, replay, source_rows

REVENUE_SQL = PER_ORDER.format(total=REVENUE, where=MONTH.format("2026-11"))


@pytest.fixture(scope="module")
def shop(tmp_path_factory):
    return two_weeks(tmp_path_factory.mktemp("receipts"))


def test_the_same_question_got_two_answers(shop):
    _, _, receipts = shop
    first, second = receipts[1], receipts[5]
    assert first["sql"] == second["sql"] and first["load"] != second["load"]
    assert (round(float(first["value"]), 2), round(float(second["value"]), 2)) == (31084.34, 27297.59)


def test_every_answer_can_be_repeated_exactly(shop):
    con, _, receipts = shop
    assert [str(replay(con, r)) for r in receipts] == [r["value"] for r in receipts]


def test_the_trace_ends_at_the_row_we_planted(shop):
    con, wrong, receipts = shop
    order, share = pieces(con, receipts[1])[0]
    assert order == wrong[1] and round(share, 2) == 3825
    assert [row for row in source_rows(con, receipts[1], order) if row[0] == "payments"][0][1] == wrong[2] * 100


def test_the_shares_add_up_to_the_answer(shop):
    con, _, receipts = shop
    for r in receipts:
        assert round(float(sum(share for _, share in pieces(con, r))), 2) == round(float(r["value"]), 2)


def test_other_answers_that_used_the_bad_row(shop):
    con, wrong, receipts = shop
    assert [row[0] for row in also_wrong(con, receipts, wrong[1])] == ["A-0002", "A-0004"]


def test_a_query_without_a_final_sum_or_count_is_refused(shop):
    con, _, receipts = shop
    with pytest.raises(ValueError, match="can't be split"):
        pieces(con, receipts[1] | dict(sql=REVENUE_SQL.replace("sum((", "avg((")))


def test_rows_that_do_not_add_up_are_refused(shop):
    con, _, receipts = shop
    with pytest.raises(ValueError, match="don't add up"):
        pieces(con, receipts[1] | dict(value="1.00"))


def test_columns():
    con, _ = build()
    look_at(con, 1)
    assert columns(REVENUE_SQL, con) == dict(result=["fx.to_gbp", "payments.amount", "refunds.amount"], filters=["orders.is_test", "orders.placed_at", "orders.status"])
    assert columns(PER_ORDER.format(total=ORDERS, where="true"), con)["result"] == []


def test_what_each_missing_record_costs():
    results = dict(cases())
    assert "berlin-2026-11-19.csv" in results["Nothing is missing"]
    assert "Nobody knows" in results["The query"] and "27,297.59" in results["The data version"]
    assert "but not where" in results["The file and line of each row"] and "Stopped" in results["The old rows, because corrections overwrite them"]


def test_a_load_is_only_used_once_it_has_arrived():
    con, _ = build()
    assert load_on(con, "2026-12-13") + 1 == load_on(con, "2026-12-14")


def test_the_tool_gives_the_model_an_id_and_the_app_the_receipt(tmp_path):
    con, _ = build()
    tool = sales_tool(con, "What was our revenue in November 2026?", load_on(con, "2026-12-01"), "2026-12-01", tmp_path / "receipts.jsonl")
    message = tool.invoke(dict(type="tool_call", id="1", name="run_sql", args=dict(sql=REVENUE_SQL)))
    assert "(answer A-0001)" in message.content and message.artifact["sql"] == REVENUE_SQL
    assert json.loads((tmp_path / "receipts.jsonl").read_text(encoding="utf-8")) == message.artifact


def test_the_openlineage_event(shop):
    made = json.loads(Serde.to_json(event(shop[2][1], "2026-12-01T10:00:00Z")))
    assert made["job"]["facets"]["sql"]["query"] == REVENUE_SQL
    assert {d["name"] for d in made["inputs"]} == {"fx", "orders", "payments", "refunds"} and made["inputs"][0]["facets"]["version"]["datasetVersion"] == "123"
    assert [f["field"] for f in made["outputs"][0]["facets"]["columnLineage"]["fields"]["value"]["inputFields"]] == ["to_gbp", "amount", "amount"]
