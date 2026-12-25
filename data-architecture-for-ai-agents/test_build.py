"""Run with: python -m pytest -q"""
import json

import pytest

import feed
from agent import ALL_PARTS, Guess, build
from load import load, wrong_shape
from metrics import rows_behind
from situations import NOVEMBER, OWNER, SITUATIONS, everything

READS = {
    NOVEMBER: ("number", "revenue", "2026-11", "all"),
    "What is Berlin's revenue in December 2026 so far?": ("number", "revenue", "2026-12", "Berlin"),
    "What was London's revenue in November 2026?": ("number", "revenue", "2026-11", "London"),
    "How did we do last month?": ("unclear", "revenue", "2026-11", "all"),
    "How did we do last month? (revenue)": ("number", "revenue", "2026-11", "all"),
}


class Script:
    """A stand-in for the model that reads every question correctly."""

    def with_structured_output(self, schema, **_):
        self.schema = schema
        return self

    def invoke(self, messages):
        kind, metric, month, shop = READS[messages[-1][1]]
        request = dict(metric=metric, month=month, shop=shop)
        return {"parsed": Guess(**request) if self.schema is Guess else self.schema(reply="Which number do you mean?", kind=kind, **request)}


@pytest.fixture(scope="module")
def results():
    return everything(Script())


@pytest.fixture
def two_nights(tmp_path):
    def make(berlin=None):
        feed.write_night(tmp_path / "last-night", feed.YESTERDAY)
        feed.write_night(tmp_path / "tonight", feed.TONIGHT, berlin)
        return tmp_path / "tonight", tmp_path / "last-night"
    return make


def test_the_number_matches_plain_python():
    total = sum(row["amount"] * rate for shop, rate in (("London", 1), ("Berlin", 0.85)) for row in feed.lines(shop, feed.TONIGHT)
                if row["status"] == "paid" and not row["is_test"] and f"{row['placed_at']:%m}" == "11")
    assert round(total, 2) == 27297.59 == SITUATIONS["A normal night"][3]


def test_the_whole_build(results):
    whole = {name: by_part["nothing"] for name, by_part in results.items()}
    assert [r["value"] for r in whole.values()] == [27297.59, 27297.59, None, None, None, None, 27236.99]
    assert "Data up to 2026-12-10" in whole["A column is replaced"]["reply"]
    assert "nothing has arrived from Berlin" in whole["A file stops early"]["reply"]
    assert "far above" in whole["One amount is in cents"]["reply"]
    assert "covers Berlin only" in whole["The wrong person asks"]["reply"]
    assert whole["The question is unclear"]["asks"]


def test_taking_one_part_away(results):
    changed = {(name, part): r["value"] for name, by_part in results.items() for part, r in by_part.items() if (r["reply"], r["value"]) != (by_part["nothing"]["reply"], by_part["nothing"]["value"])}
    assert changed == {
        ("A column is replaced", "contract"): None,
        ("A file stops early", "checks"): 2061.93,
        ("One amount is in cents", "checks"): 31084.34,
        ("The wrong person asks", "permission"): 18211.60,
        ("The question is unclear", "asking"): 27297.59,
    }


def test_the_small_error_can_be_traced(two_nights, tmp_path):
    night = load(*two_nights(feed.a_day_too_low), ALL_PARTS)
    state = build(Script(), night, tmp_path / "receipts.jsonl").invoke({"question": NOVEMBER, "user": OWNER}, {"configurable": {"thread_id": "1"}})
    rows = rows_behind(night, state["receipt"], day="2026-11-20")
    berlin = [row for row in rows if "Berlin" in row[2]]
    assert berlin and round(sum(row[1] for row in berlin) / 9, 2) == pytest.approx(27297.59 - 27236.99, abs=0.02)
    order, _, file, line = berlin[0]
    assert (tmp_path / file).read_text(encoding="utf-8").splitlines()[line - 1].startswith(f"{order},")


def test_the_user_answers_and_gets_a_number(two_nights, tmp_path):
    from langgraph.types import Command
    agent = build(Script(), load(*two_nights(), ALL_PARTS), tmp_path / "receipts.jsonl")
    thread = {"configurable": {"thread_id": "1"}}
    assert "__interrupt__" in agent.invoke({"question": "How did we do last month?", "user": OWNER}, thread)
    assert agent.invoke(Command(resume="revenue"), thread)["receipt"]["value"] == 27297.59


def test_a_receipt_has_what_you_need(two_nights, tmp_path):
    night = load(*two_nights(), ALL_PARTS)
    build(Script(), night, tmp_path / "receipts.jsonl").invoke({"question": NOVEMBER, "user": OWNER}, {"configurable": {"thread_id": "1"}})
    receipt = json.loads((tmp_path / "receipts.jsonl").read_text(encoding="utf-8"))
    assert set(receipt) == {"id", "asked_by", "question", "sql", "files", "value"} and receipt["files"]["Berlin"].startswith("tonight/Berlin.csv ")
    assert night.con.execute(receipt["sql"]).fetchone()[0] == pytest.approx(receipt["value"], abs=0.005)


def test_no_email_reaches_the_table(two_nights):
    con = load(*two_nights(), ALL_PARTS).con
    assert "customer_email" not in [row[0] for row in con.execute("DESCRIBE orders").fetchall()]
    assert not any("@" in str(row) for row in con.execute("FROM orders").fetchall())


def test_the_contract_notices(two_nights, tmp_path):
    con = load(*two_nights(), ALL_PARTS).con
    bad = tmp_path / "bad.csv"
    import duckdb
    fresh = duckdb.connect()
    assert wrong_shape(fresh, tmp_path / "none.csv") == "no file"
    bad.write_text("order_id,placed_at,status,amount,is_test\n1,2026-11-01 10:00:00,refunded,12.5,False\n", encoding="utf-8")
    assert wrong_shape(fresh, bad) == "unknown status: refunded"
    con.close()
