import json

import pytest

from purchases import REQUESTS
from quote import CATALOGUE, RULES, Choice, Quote, QuoteOrNot, judge, read, to_quote
from score import stops_at

GOOD = dict(sku="DOCK-01", quantity=2, unit_price_cents=12900, currency="USD")


def test_a_right_quote_passes():
    assert judge(json.dumps(GOOD), ("DOCK-01", 2)) == "right"


@pytest.mark.parametrize("change, result", [
    (dict(unit_price_cents=9900), "wrong price"),
    (dict(sku="DOCK-02"), "wrong item or quantity"),
    (dict(quantity=3), "wrong item or quantity"),
    (dict(quantity=True), "wrong shape"),
    (dict(quantity="2"), "wrong shape"),
    (dict(quantity=0), "wrong shape"),
    (dict(unit_price_cents=129.0), "wrong shape"),
    (dict(currency="EUR"), "wrong shape"),
    (dict(note="urgent"), "wrong shape"),
])
def test_what_each_fault_is_called(change, result):
    assert judge(json.dumps(GOOD | change), ("DOCK-01", 2)) == result


@pytest.mark.parametrize("text", ["", "Two docks at $129.", "```json\n" + json.dumps(GOOD) + "\n```"])
def test_text_around_the_json_is_not_json(text):
    assert judge(text, ("DOCK-01", 2)) == "not JSON"


def test_a_missing_field_is_the_wrong_shape():
    assert judge(json.dumps({k: v for k, v in GOOD.items() if k != "currency"}), ("DOCK-01", 2)) == "wrong shape"


def test_a_valid_quote_for_something_we_do_not_sell_is_caught():
    assert read(json.dumps(GOOD))[1] == ""  # The shape is fine.
    assert judge(json.dumps(GOOD), None) == "quote for something we don't sell"


def test_the_way_out():
    nothing = json.dumps(dict(in_catalogue=False, quote=None))
    assert judge(nothing, None, QuoteOrNot) == "says it isn't there"
    assert judge(nothing, ("DOCK-01", 2), QuoteOrNot) == "missed an item we have"
    assert judge(json.dumps(dict(in_catalogue=True, quote=GOOD)), ("DOCK-01", 2), QuoteOrNot) == "right"


def test_a_choice_gets_its_price_from_the_catalogue():
    assert judge('{"sku": "DOCK-01", "quantity": 2}', ("DOCK-01", 2), Choice) == "right"
    assert to_quote(Choice(sku="DOCK-01", quantity=2)) == Quote(**GOOD)
    assert judge('{"sku": "not in catalogue", "quantity": 3}', None, Choice) == "says it isn't there"
    assert judge('{"sku": "DESK-09", "quantity": 3}', None, Choice) == "wrong shape"
    assert judge('{"sku": "DOCK-01", "quantity": 2, "unit_price_cents": 9900}', ("DOCK-01", 2), Choice) == "wrong shape"
    listed = Choice.model_json_schema()["properties"]["sku"]["enum"]
    assert listed == [*CATALOGUE, "not in catalogue"]


def test_each_check_stops_its_own_fault():
    text = lambda **change: json.dumps(GOOD | change)
    assert stops_at("Sure!", Quote, ("DOCK-01", 2)) == "shape"
    assert stops_at(text(), Quote, None) == "request"
    assert stops_at(text(unit_price_cents=9900), Quote, ("DOCK-01", 2)) == "catalogue"
    assert stops_at(text(), Quote, ("DOCK-01", 2), allowed=False) == "approval"
    assert stops_at(text(), Quote, ("DOCK-01", 2), budget_cents=25000) == "approval"
    assert stops_at(text(), Quote, ("DOCK-01", 2), budget_cents=30000) is None


def test_the_requests_match_the_catalogue():
    assert [kind for kind, *_ in REQUESTS] == ["plain"] * 6 + ["old price"] * 6 + ["not there"] * 6
    assert len({request for _, request, _ in REQUESTS}) == 18
    for kind, request, wanted in REQUESTS:
        assert (wanted is None) == (kind == "not there")
        assert wanted is None or wanted[0] in CATALOGUE
    for name, cents in CATALOGUE.values():
        assert f"${cents / 100:.2f}" in RULES and not any(f"${cents / 100:.2f}" in request for _, request, _ in REQUESTS)
