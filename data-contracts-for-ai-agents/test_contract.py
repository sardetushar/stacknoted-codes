import subprocess
import sys
from pathlib import Path

import pytest

from agent import Sql, ask, open_file, what_it_sees, what_the_contract_says
from bench import NOVEMBER, answers, is_right
from feed import CHANGES, usual, write
from gate import deliver, problems

COLUMN, LIMIT, KNOWN, UNIQUE, SHOPS, OCTOBER = "is present", "maximum of 2000", "only contains enum values", "no duplicate", "Both shops", "October still"
EXPECTED = {
    "nothing changed": set(), "column renamed": {COLUMN, OCTOBER}, "pounds became pence": {LIMIT, OCTOBER}, "tax now included": {OCTOBER},
    "tax included from November": set(),  # Nothing here can see this one.
    "new status": {KNOWN, OCTOBER}, "orders sent twice": {UNIQUE}, "Berlin missing": {SHOPS, OCTOBER}}
RIGHT_SQL = "SELECT round(sum(amount), 2) FROM sales WHERE status = 'paid' AND NOT is_test AND placed_at >= '2026-11-01' AND placed_at < '2026-12-01'"


class Script:
    def __init__(self, sql):
        self.sql = sql

    def with_structured_output(self, *_, **__):
        return self

    def invoke(self, messages):
        self.messages = messages
        return {"parsed": Sql(sql=self.sql) if self.sql else None}


@pytest.fixture
def usual_file(tmp_path):
    write("nothing changed", tmp_path / "sales.csv")
    return tmp_path / "sales.csv"


@pytest.mark.parametrize("change", CHANGES)
def test_which_check_notices_each_change(change, tmp_path):
    write(change, tmp_path / "sales.csv")
    failed = problems(tmp_path / "sales.csv")
    seen = {check for check in (COLUMN, LIMIT, KNOWN, UNIQUE, SHOPS, OCTOBER) if any(check in line for line in failed)}
    assert seen == EXPECTED[change], failed


def test_a_file_that_fails_never_replaces_the_good_one(tmp_path, usual_file):
    good = tmp_path / "last-good.csv"
    assert deliver(usual_file, good) is None
    before = good.read_bytes()
    write("pounds became pence", usual_file)
    message = deliver(usual_file, good)
    assert "wasn't used" in message and "maximum of 2000" in message and good.read_bytes() == before


def test_the_answers_are_the_ones_the_other_guides_use():
    right = answers()
    assert round(right[NOVEMBER], 2) == 27297.59 and round(right["What was our revenue in October 2026?"], 2) == 26102.21


def test_the_agent_sees_the_columns_in_the_file_and_the_notes(tmp_path, usual_file):
    model = Script(RIGHT_SQL)
    answer, sql = ask(model, NOVEMBER, open_file(usual_file), what_the_contract_says())
    assert is_right(answer, 27297.59) and sql == RIGHT_SQL
    prompt = model.messages[0][1]
    assert "Tax is not included" in prompt and "amount DOUBLE" in prompt
    write("column renamed", tmp_path / "new.csv")
    assert "total DOUBLE" in what_it_sees(open_file(tmp_path / "new.csv"))


def test_the_same_query_on_each_changed_file(tmp_path):
    seen = {}
    for change in CHANGES:
        write(change, tmp_path / "sales.csv")
        seen[change] = ask(Script(RIGHT_SQL), NOVEMBER, open_file(tmp_path / "sales.csv"))[0]
    assert seen["nothing changed"] == 27297.59 and seen["pounds became pence"] == 2729759
    assert seen["tax now included"] == seen["tax included from November"] == pytest.approx(32757.11, abs=0.05)
    assert str(seen["column renamed"]).startswith("error")


def test_a_query_cannot_read_other_files(usual_file):
    assert str(ask(Script("SELECT content FROM read_text('agent.py')"), "?", open_file(usual_file))[0]).startswith("error")


def test_no_reply_from_the_model_is_not_an_answer(usual_file):
    assert ask(Script(None), "?", open_file(usual_file)) == (None, None)


def test_the_new_contract_is_reported_as_breaking():
    tool = Path(sys.executable).with_name("datacontract.exe" if sys.platform == "win32" else "datacontract")
    here = Path(__file__).parent
    result = subprocess.run([tool, "breaking", here / "contract.yaml", here / "contract-next.yaml"], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 1 and "schema.sales.properties.amount" in result.stdout


def test_sample_rows():
    assert len(usual()) == 484 and usual()[0] == dict(order_id=1, shop="Berlin", placed_at="2026-09-28 00:30:00", status="paid", amount=140.25, is_test="false")
