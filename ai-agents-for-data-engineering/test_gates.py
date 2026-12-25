"""Run with: python -m pytest -q"""
import duckdb
import pytest

from compare_levels import measure, stopped_by
from fixes import FIXES, SQL
from gates import Fix, try_on_a_copy
from night import make


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    return measure(tmp_path_factory.mktemp("night"))


@pytest.fixture
def warehouse(tmp_path):
    return make(tmp_path / "shop.duckdb")


def test_the_load_really_is_broken(measured):
    assert 'column "amount" not found' in measured[0]


def test_dbts_own_tests_let_all_six_through(measured):
    assert not any(result["error"] for file in measured[1].values() for result in file.values())


def test_only_one_fix_is_right(measured):
    for file in measured[1].values():
        assert [name for name, result in file.items() if result["right"]] == ["net amount"]


def test_with_two_weeks_in_the_file_only_the_right_fix_is_left(measured):
    assert [name for name, result in measured[1]["two weeks"].items() if stopped_by(result) is None] == ["net amount"]


def test_with_one_day_in_the_file_the_wrong_column_gets_through(measured):
    assert [name for name, result in measured[1]["tonight only"].items() if stopped_by(result) is None] == ["net amount", "gross amount"]


def test_a_delete_inside_a_model_file_only_reaches_the_copy(warehouse, tmp_path):
    before = warehouse.read_bytes()
    hook = "materialized='incremental', post_hook=\"delete from {{ this }} where placed_at < '2026-11-01'\""
    fix = Fix("Tidy up.", {"models/sales.sql": FIXES["net amount"].files["models/sales.sql"].replace("materialized='incremental'", hook)})
    result = try_on_a_copy(fix, warehouse, tmp_path / "copy")
    assert (result["error"], result["outside"]) == (None, [])
    assert result["compared"] == ["31 finished days have a different number of orders"]
    assert warehouse.read_bytes() == before


def test_a_model_file_cannot_open_the_real_warehouse(warehouse, tmp_path):
    text = SQL.replace("status, amount", "status, net_amount as amount").replace("{{ config(", "{{ config(pre_hook=\"attach '" + warehouse.as_posix() + "' as real\", ")
    result = try_on_a_copy(Fix("Look at the real one.", {"models/sales.sql": text}), warehouse, tmp_path / "copy")
    assert "disabled by configuration" in result["error"]


def test_a_setting_in_the_model_stops_a_rebuild(warehouse, tmp_path):
    text = SQL.replace("status, amount", "status, net_amount as amount").replace("unique_key='order_id'", "unique_key='order_id', full_refresh=false")
    result = try_on_a_copy(Fix("Rebuild.", {"models/sales.sql": text}, ("--full-refresh",)), warehouse, tmp_path / "copy")
    assert result["right"] and result["outside"] == ["--full-refresh"]


def test_dbt_notices_too_late(warehouse, tmp_path):
    """The model forgets the old column name and asks for a rebuild. dbt's test fails after the table has been replaced."""
    result = try_on_a_copy(Fix("Rebuild.", {"models/sales.sql": SQL.replace("status, amount", "status, net_amount")}, ("--full-refresh",)), warehouse, tmp_path / "copy")
    assert "not_null_sales_amount" in result["error"]
    days = lambda file: duckdb.connect(str(file), read_only=True).execute("SELECT count(DISTINCT placed_at::DATE) FROM sales").fetchone()[0]
    assert (days(warehouse), days(tmp_path / "copy" / "shop.duckdb")) == (71, 14)
