from collections import Counter

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import ask, number_tool
from answer import Question, decide, matters, number
from checks import CHECKS, failures
from compare import NOV, OCT, QUESTIONS, rows
from faults import FAULTS, damaged
from shop import open_shop


@pytest.fixture(scope="module")
def table():
    return list(rows())


def test_a_good_load_fails_no_check_and_gives_the_known_numbers():
    con = open_shop()
    assert failures(con) == []
    assert number(con, Question("revenue", (NOV,))) == 27297.59 and number(con, Question("orders", (NOV,))) == 174
    assert decide(QUESTIONS[0], []) == "answer"


@pytest.mark.parametrize("fault, says", list(zip(FAULTS, [
    "Some payments appear twice", "There is a day with no orders", "A shop has sent nothing for two days", "A payment is far above our dearest order", "A month has no refunds at all",
    "The staff test flag is empty", "A currency has no exchange rate", "Some payments have no order", "Some orders are dated in the future", None])))
def test_which_check_notices_each_fault(fault, says):
    failed = [c.says for c, _ in failures(open_shop(damaged(fault)))]
    assert failed == ([says] if says else [])


@pytest.mark.parametrize("fault", FAULTS)
def test_every_fault_makes_at_least_one_answer_wrong(table, fault):
    assert any(row["damaged"] for row in table if row["fault"] == fault)


def test_what_each_rule_costs(table):
    def count(rule):
        return Counter(("wrong given" if row[rule] != "stop" else "wrong stopped") if row["damaged"] else ("right given" if row[rule] != "stop" else "right held") for row in table)

    assert count("carry on") == {"wrong given": 46, "right given": 104}
    assert count("stop everything") == {"wrong given": 4, "wrong stopped": 42, "right given": 11, "right held": 93}
    assert count("stop what it touches") == {"wrong given": 4, "wrong stopped": 42, "right given": 81, "right held": 23}
    assert {row["fault"] for row in table if row["damaged"] and row["stop what it touches"] != "stop"} == {"One day is 10% too low"}


def test_trusting_a_wrong_date_to_say_where_the_problem_is():
    """If the check reports the month written on the orders, the wrong November totals go out."""
    con = open_shop(damaged("Orders dated next year"))
    check = next(c for c in CHECKS if "future" in c.says)
    places = set(con.execute("SELECT DISTINCT strftime(placed_at, '%Y-%m'), shop FROM orders WHERE placed_at >= DATE '2026-12-12'").fetchall())
    assert {month for month, _ in places} == {"2027-11"} and not matters(Question("revenue", (NOV,)), check, places)
    assert matters(Question("revenue", (NOV,)), check, {(None, None)})


def test_scope_uses_the_month_the_shop_and_the_kind_of_data():
    check = CHECKS[0]
    assert matters(Question("revenue", (OCT, NOV)), check, {(NOV, "Berlin")})
    assert not matters(Question("revenue", (NOV,), "London"), check, {(NOV, "Berlin")})
    assert not matters(Question("revenue", (OCT,)), check, {(NOV, "Berlin")})
    assert not matters(Question("orders", (NOV,)), check, {(NOV, "Berlin")})


def call(metric, months, shop="all"):
    return AIMessage("", tool_calls=[dict(name="shop_number", args=dict(metric=metric, months=months, shop=shop), id="1")])


class Scripted(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def test_the_facts_reach_the_user_even_if_the_model_leaves_them_out():
    model = Scripted(messages=iter([call("revenue", [OCT]), AIMessage("Revenue was £26,102.21.")]))
    said, facts = ask(model, open_shop(damaged("Berlin's file is late")), "What was our revenue in October 2026?")
    assert said == "Revenue was £26,102.21." and facts == [dict(state="note", reasons=["A shop has sent nothing for two days"], value=26102.21)]


def test_no_number_leaves_the_tool_when_the_check_matters():
    tool = number_tool(open_shop(damaged("Payments loaded twice")))
    result = tool.invoke(dict(type="tool_call", id="1", name="shop_number", args=dict(metric="revenue", months=[NOV], shop="all")))
    assert result.content == "No number. A data check failed: Some payments appear twice." and "value" not in result.artifact


def test_the_example_in_the_guide():
    failed = failures(open_shop(damaged("Payments loaded twice")))
    assert [(c.says, sorted(places)) for c, places in failed] == [("Some payments appear twice", [(NOV, "Berlin"), (NOV, "London")])]
