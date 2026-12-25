from collections import defaultdict
from zoneinfo import ZoneInfo

import pytest

from move import BY_MONTH, SO_FAR, measure, twins
from own_file import check
from shop import make_rows


@pytest.fixture(scope="session")
def result(tmp_path_factory):
    return measure(tmp_path_factory.mktemp("move"))


@pytest.fixture(scope="session")
def by_python():
    """The same numbers without dbt or SQL."""
    orders, _, payments, refunds = make_rows()
    kept = defaultdict(float)
    for _, order, amount in payments:
        kept[order] += amount
    for _, order, amount in refunds:
        kept[order] -= amount
    real = [(placed.astimezone(ZoneInfo("Europe/London")).date().isoformat(), shop, kept[i] * (1 if currency == "GBP" else .85))
            for i, shop, _, placed, status, currency, test in orders if status == "paid" and not test]
    november = sorted(money for day, _, money in real if day.startswith("2026-11"))
    middle = len(november) // 2
    total = lambda start, shops=("London", "Berlin"): sum(money for day, shop, money in real if day.startswith(start) and shop in shops)
    return dict(
        revenue=sum(november), orders=len(november), average_order_value=sum(november) / len(november), largest_order=november[-1],
        median_order=(november[middle - 1] + november[middle]) / 2 if len(november) % 2 == 0 else november[middle], berlin_revenue=total("2026-11", ("Berlin",)),
        revenue_change=total("2026-11") - total("2026-10"), revenue_month_to_date=sum(money for day, _, money in real if "2026-11-01" <= day <= "2026-11-15"))


@pytest.mark.parametrize("name", [*BY_MONTH, SO_FAR])
def test_dbt_agrees_with_plain_python(result, by_python, name):
    assert result["dbt"][name] == pytest.approx(by_python[name], abs=.01)


@pytest.mark.parametrize("where, missing", [("back_in_dbt", {"revenue_change"}), ("orionbelt", {"revenue_change", "median_order"})])
def test_what_arrives_is_right_apart_from_the_running_total(result, where, missing):
    assert set(result["dbt"]) - set(result[where]) == missing
    same = {name for name, value in result[where].items() if value == pytest.approx(result["dbt"][name], abs=.01)}
    assert set(result[where]) - same == {SO_FAR}


def test_the_running_total_turns_into_one_day(result):
    assert result["dbt"][SO_FAR] == 13522.98 and result["back_in_dbt"][SO_FAR] == result["orionbelt"][SO_FAR] == 911.17
    assert result["ossie"][SO_FAR] == result["ossie"]["revenue"]


def test_the_check_for_twins_finds_it(result):
    assert twins(result["ossie"]) == [["revenue", SO_FAR]]


def test_every_change_by_the_converters_comes_with_a_warning(result):
    assert {line.split()[1] for line in result["converter_said"]} == {SO_FAR, "revenue_change"}
    assert len(result["orionbelt_said"]) == 1 and "median_order" in result["orionbelt_said"][0]


def test_dbts_own_file_turns_the_change_into_zero_without_a_warning(result):
    now, before = result["dbt_own"]["revenue_change"].split(" - ")
    assert now == before == "SUM(order_revenue.gbp)"
    assert not any("revenue_change" in line for line in result["dbt_said"]) and any(SO_FAR in line for line in result["dbt_said"])


def test_dbt_cannot_use_its_own_file(tmp_path):
    steps = check(tmp_path)
    assert "does not match any dbt model" in steps["as dbt wrote it"]
    assert steps["table name without quotation marks"] == "worked"
    assert "Invalid aggregation time dimension" in steps["then asking for revenue"]
