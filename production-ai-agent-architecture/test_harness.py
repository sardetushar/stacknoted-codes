import pytest

from faults import FAULTS, results
from harness import Desk, run
from parts import Audit


@pytest.fixture(scope="module")
def table():
    return results()


@pytest.mark.parametrize("fault, orders, asked, ending", [
    ("nothing goes wrong", 1, 1, "ordered PO-1"), ("supplier down once", 1, 1, "ordered PO-1"), ("supplier stays down", 0, 0, "stopped: a fact is missing"),
    ("approval waits 40 minutes", 1, 2, "ordered PO-1"), ("price goes from 12 to 19", 1, 2, "ordered PO-1"),
    ("order placed, answer lost", 1, 1, "ordered PO-1"), ("order agent loses access", 0, 1, "refused: access removed")])
def test_ending(table, fault, orders, asked, ending):
    r = table[fault]
    assert (r["orders"], r["asked"], r["status"]) == (orders, asked, ending)


def test_new_price_is_approved_before_it_is_paid(table):
    desk = table["price goes from 12 to 19"]["desk"]
    assert [line["total"] for line in desk.audit.lines if line["did"] == "approved"] == [480, 760]
    assert desk.supplier.orders == [("restock-2026-12-24", 40, 19)]


def test_every_order_has_an_approval_before_it_in_the_log(table):
    for r in table.values():
        did = [line["did"] for line in r["desk"].audit.lines]
        assert "ordered" not in did or did.index("approved") < did.index("ordered")


def test_changed_or_missing_line_breaks_the_log():
    desk = Desk()
    run(desk)
    assert desk.audit.intact()
    desk.audit.lines[2]["total"] = 48
    assert not desk.audit.intact()
    other = Desk()
    run(other)
    del other.audit.lines[1]
    assert not other.audit.intact()


def test_private_values_are_not_logged():
    audit = Audit()
    audit.add(0, "order-agent", "signed in", token="abc123", email="mia@customer.example")
    assert "abc123" not in str(audit.lines) and "customer.example" not in str(audit.lines)


def test_all_faults_are_covered(table):
    assert set(table) == set(FAULTS) and all(r["log intact"] for r in table.values())
