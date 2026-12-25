import copy
from decimal import Decimal

import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain.messages import AIMessage

from november import AGREED, answers
from ready import CARD, gaps
from shop import open_shop
from tools import described_schema, revenue_tool, schema_tool


def without(section, key=None):
    card = copy.deepcopy(CARD)
    if key is None:
        del card[section]
    elif isinstance(card[section], list):
        card[section].remove(key)
    else:
        del card[section][key]
    return card


def test_eight_ways_give_eight_answers():
    assert [str(v) for v in answers().values()] == ["269.00", "320.00", "349.00", "1268.00", "290.00", "469.00", "219.00", "150.00"]


def test_agreed_answer_by_hand():
    assert 100 + (200 - 60) * Decimal("0.85") + 50 == 269


def test_agreed_query_ignores_the_connection_time_zone():
    assert {open_shop(time_zone=z).execute(AGREED).fetchone()[0] for z in ("UTC", "Europe/Berlin", "America/New_York", "Asia/Tokyo")} == {Decimal("269.00")}


def test_the_card_uses_the_agreed_query():
    assert open_shop().execute(CARD["metric"]["query"], {"month": "2026-11-01"}).fetchone()[0] == Decimal("269.00")


# Take out one written rule at a time. Only the matching gap may appear.
ONE_RULE = [
    ("metric", "subtracts", "Definition: nobody wrote down subtracts"),
    ("metric", "month_cut_in", "Definition: nobody wrote down month_cut_in"),
    ("values", "status", "Values: orders.status has cancelled, paid and no explanation"),
    ("values", "is_test", "Values: orders.is_test has False, True and no explanation"),
    ("units", "payments.amount", "Units: payments.amount has no unit"),
    ("units", "orders.placed_at", "Units: orders.placed_at has no time zone rule"),
    ("repeats", "order_items", "Joins: order_items lists the same order up to 3 times"),
    ("hidden", "orders.customer_email", "Access: orders.customer_email looks personal and the agent is shown it"),
    ("freshness", None, "Freshness: no rule for how recent each load must be"),
    ("trail", None, "Trail: nothing says what to save with each answer"),
]


@pytest.mark.parametrize("section, key, expected", ONE_RULE)
def test_removing_one_rule_reports_one_gap(section, key, expected):
    assert gaps(open_shop(), without(section, key)) == [expected]


def test_nothing_written_and_everything_written():
    assert len(gaps(open_shop(), {})) == 16
    assert gaps(open_shop(), CARD) == []


def test_new_status_is_reported():
    con = open_shop()
    con.execute("INSERT INTO orders VALUES (7,'London','fay@example.com','2026-11-21 09:00+00','part_refunded','GBP',false)")
    assert gaps(con, CARD) == ["Values: orders.status has part_refunded and no explanation"]


def test_late_file_stops_the_answer():
    reply = revenue_tool(open_shop(late_feed=True)).invoke({"month": "2026-11"})
    assert reply["answer"] is None and reply["why"] == ["Freshness: Berlin is loaded through 2026-11-14, which doesn't cover 2026-11"]


def test_answer_carries_its_trail():
    reply = revenue_tool(open_shop()).invoke({"month": "2026-11"})
    assert (reply["answer"], reply["definition"], reply["loaded_through"]) == ("269.00 GBP", "revenue v3", "2026-12-01 02:00 UTC")


def test_what_the_usual_schema_text_shows_and_hides():
    con = open_shop()
    lookup, tables = schema_tool(con), {"table_names": "orders, order_items, payments, refunds, fx"}
    text = lookup.invoke(tables)
    assert text.count("@example.com") == 3
    con.execute("COMMENT ON COLUMN orders.placed_at IS 'Months are cut in London time'")
    assert lookup.invoke(tables) == text
    assert con.execute("SELECT comment FROM duckdb_columns() WHERE column_name = 'placed_at'").fetchone()[0].startswith("Months")
    better = described_schema(con).invoke({"table_names": "orders, order_items"})
    assert "customer_email" not in better and "cut into days and months in London" in better


# What the check can't see.
def test_a_wrong_rule_still_passes():
    card = copy.deepcopy(CARD)
    card["metric"]["month_cut_in"] = "Europe/Berlin"
    card["metric"]["query"] = card["metric"]["query"].replace("Europe/London", "Europe/Berlin")
    assert gaps(open_shop(), card) == []
    assert revenue_tool(open_shop(), card).invoke({"month": "2026-11"})["answer"] == "219.00 GBP"


def test_a_personal_column_with_a_plain_name_is_missed():
    con = open_shop()
    con.execute("ALTER TABLE orders RENAME customer_email TO contact")
    assert gaps(con, CARD) == []


def test_the_tool_works_inside_an_agent():
    class Scripted(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    model = Scripted(messages=iter([
        AIMessage("", tool_calls=[{"name": "monthly_revenue", "args": {"month": "2026-11"}, "id": "1"}]),
        AIMessage("Scripted closing message"),
    ]))
    result = create_agent(model, [revenue_tool(open_shop())]).invoke({"messages": [{"role": "user", "content": "What was our revenue in November?"}]})
    assert '"269.00 GBP"' in result["messages"][2].content
