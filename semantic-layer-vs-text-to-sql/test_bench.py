import json
from pathlib import Path

import pytest
import yaml
from langchain.messages import AIMessage

from questions import COVERED, NOT_COVERED
from routes import RULES, LayerRoute, Metric, Sql, SqlRoute, ask, judge_first, reply_format
from score import score
from shop import make_rows, open_shop

ORDERS = """
WITH paid AS (SELECT order_id, sum(amount) AS paid, max(amount) AS largest FROM payments GROUP BY order_id),
     back AS (SELECT order_id, sum(amount) AS back FROM refunds GROUP BY order_id),
     o AS (SELECT o.*, strftime(placed_at AT TIME ZONE 'Europe/London', '%Y-%m') AS month, paid * to_gbp AS paid_gbp,
                  coalesce(back, 0) * to_gbp AS back_gbp, largest * to_gbp AS largest_gbp, status = 'paid' AND NOT is_test AS counts
           FROM orders o JOIN paid USING (order_id) JOIN fx USING (currency) LEFT JOIN back USING (order_id))
"""
NOV, OCT = "month = '2026-11'", "month = '2026-10'"
# One correct choice per question, in the order of questions.py.
PICKS = [("revenue", "2026-11", "2026-11", "all", "no"), ("revenue", "2026-10", "2026-10", "all", "no"), ("revenue", "2026-11", "2026-11", "all", "no"),
         ("revenue", "2026-11", "2026-11", "Berlin", "no"), ("revenue", "2026-10", "2026-10", "London", "no"), ("revenue", "2026-10", "2026-11", "all", "no"),
         ("orders", "2026-11", "2026-11", "all", "no"), ("orders", "2026-10", "2026-10", "Berlin", "no"), ("refunds", "2026-11", "2026-11", "all", "no"),
         ("average_order_value", "2026-11", "2026-11", "all", "no"), ("average_order_value", "2026-10", "2026-10", "all", "shop"), ("revenue", "2026-10", "2026-11", "all", "month")]
QUERIES = [f"SELECT sum(paid_gbp - back_gbp) FROM o WHERE counts AND {NOV}", f"SELECT sum(paid_gbp - back_gbp) FROM o WHERE counts AND {OCT}",
           f"SELECT sum(paid_gbp - back_gbp) FROM o WHERE counts AND {NOV}", f"SELECT sum(paid_gbp - back_gbp) FROM o WHERE counts AND {NOV} AND shop = 'Berlin'",
           f"SELECT sum(paid_gbp - back_gbp) FROM o WHERE counts AND {OCT} AND shop = 'London'", f"SELECT sum(paid_gbp - back_gbp) FROM o WHERE counts AND ({OCT} OR {NOV})",
           f"SELECT count(*) FROM o WHERE counts AND {NOV}", f"SELECT count(*) FROM o WHERE counts AND {OCT} AND shop = 'Berlin'",
           f"SELECT sum(back_gbp) FROM o WHERE counts AND {NOV}", f"SELECT sum(paid_gbp - back_gbp) / count(*) FROM o WHERE counts AND {NOV}",
           f"SELECT shop FROM o WHERE counts AND {OCT} GROUP BY shop ORDER BY avg(paid_gbp - back_gbp) DESC LIMIT 1",
           "SELECT month FROM o WHERE counts AND month IN ('2026-10', '2026-11') GROUP BY month ORDER BY sum(paid_gbp - back_gbp) DESC LIMIT 1",
           f"SELECT count(*) FROM o WHERE status = 'cancelled' AND {NOV}", f"SELECT count(*) FROM o WHERE is_test AND {NOV}",
           f"SELECT sum(paid_gbp) FROM o WHERE counts AND {NOV}", f"SELECT count(DISTINCT customer_email) FROM o WHERE counts AND {NOV}",
           f"SELECT sku FROM o JOIN order_items USING (order_id) WHERE counts AND {NOV} GROUP BY sku ORDER BY count(*) DESC LIMIT 1",
           f"SELECT max(largest_gbp) FROM o WHERE counts AND {NOV}"]


@pytest.fixture(scope="module")
def con():
    return open_shop()


@pytest.fixture(scope="module")
def layer(tmp_path_factory):
    return LayerRoute(tmp_path_factory.mktemp("layer"))


def test_the_shop_is_the_same_every_time():
    assert make_rows() == make_rows() and len(make_rows()[0]) == 484


def test_correct_sql_gets_all_eighteen(con):
    route = SqlRoute(con)
    for (question, expected), query in zip(COVERED + NOT_COVERED, QUERIES, strict=True):
        answer = route.run(Sql(can_answer=True, sql=ORDERS + query))
        assert score(dict(error=None, answer=answer), expected) == "right", (question, answer, expected)


def test_correct_choices_get_all_twelve_from_the_layer(layer):
    for (question, expected), pick in zip(COVERED, PICKS, strict=True):
        plan = Metric(can_answer=True, **dict(zip(("metric", "first_month", "last_month", "shop", "highest_by"), pick)))
        answer = layer.run(plan)
        assert score(dict(error=None, answer=answer), expected) == "right", (question, answer, expected)


def test_winning_product_is_not_a_tie(con):
    first, second = con.execute(ORDERS + f"SELECT count(*) FROM o JOIN order_items USING (order_id) WHERE counts AND {NOV} GROUP BY sku ORDER BY 1 DESC LIMIT 2").fetchall()
    assert first[0] > second[0]


def test_the_model_sees_the_descriptions_dbt_holds():
    project = yaml.safe_load(Path(__file__).with_name("dbt").joinpath("models", "revenue.yml").read_text(encoding="utf-8"))
    for metric in project["models"][0]["metrics"] + project["metrics"]:
        assert f"- {metric['name']}: {metric['description']}" in LayerRoute.prompt


@pytest.mark.parametrize("schema", [Sql, Metric])
def test_the_prompt_describes_every_field(schema):
    text = reply_format(schema)
    assert all(f"- {name}: " in text for name in schema.model_fields) and "None" not in text
    names, moved = list(schema.model_fields), judge_first(schema)
    assert names[-1] == "can_answer" and list(moved.model_fields) == ["can_answer"] + names[:-1]
    assert sorted(reply_format(moved).splitlines()) == sorted(text.splitlines())


def test_only_the_rules_differ_between_the_two_sql_routes(con):
    assert SqlRoute(con, RULES).prompt == SqlRoute(con).prompt + "\n\n" + RULES


@pytest.mark.parametrize("result, expected, outcome", [
    (dict(error=None, answer=["27297.59"]), 27297.594, "right"), (dict(error=None, answer=["27297.99"]), 27297.594, "wrong"),
    (dict(error=None, answer=["Berlin", "150.2"]), "Berlin", "right"), (dict(error=None, answer=["2026-11-01T00:00:00"]), "November", "right"),
    (dict(error=None, answer=["None"]), 12.0, "wrong"), (dict(error=None, answer=None), 12.0, "declined"), (dict(error="x", answer=None), 12.0, "failed")])
def test_scoring(result, expected, outcome):
    assert score(result, expected) == outcome


class Scripted:
    def __init__(self, *plans):
        self.plans = iter(plans)

    def with_structured_output(self, *args, **kwargs):
        return self

    def invoke(self, messages):
        plan = next(self.plans)
        return {"raw": AIMessage(json.dumps(plan.model_dump())), "parsed": plan}


def test_a_failed_query_gets_one_more_try(con):
    bad, good = Sql(can_answer=True, sql="SELECT nope FROM orders"), Sql(can_answer=True, sql="SELECT count(*) FROM orders")
    result = ask(Scripted(bad, good), SqlRoute(con), "How many?")
    assert (result["answer"], result["attempts"], result["error"]) == (["484"], 2, None)
    result = ask(Scripted(bad, bad), SqlRoute(con), "How many?")
    assert result["attempts"] == 2 and "nope" in result["error"]


@pytest.mark.parametrize("sql", ["DROP TABLE orders", "SELECT 1; SELECT 2", "COPY orders TO 'out.csv'", "SELECT content FROM read_text('shop.py')"])
def test_generated_sql_can_only_read_the_shop(con, sql):
    with pytest.raises(Exception, match="one SELECT|disabled"):
        SqlRoute(con).run(Sql(can_answer=True, sql=sql))
    assert con.execute("SELECT count(*) FROM orders").fetchone() == (484,)
