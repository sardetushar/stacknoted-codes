"""Ten ways a night's load can go wrong. Each takes the good rows and returns the damaged ones."""
from datetime import timedelta
from zoneinfo import ZoneInfo

from shop import make_rows

LONDON = ZoneInfo("Europe/London")


def day(moment):
    return f"{moment.astimezone(LONDON):%Y-%m-%d}"


def loaded_twice(orders, items, payments, refunds):
    """Payments for three days in November arrive a second time."""
    hit = {o[0] for o in orders if "2026-11-10" <= day(o[3]) <= "2026-11-12"}
    again = [(len(payments) + i, order, amount) for i, (_, order, amount) in enumerate((p for p in payments if p[1] in hit), 1)]
    return orders, items, payments + again, refunds


def day_missing(orders, items, payments, refunds):
    """Nothing arrives for 14 November."""
    return keep(orders, items, payments, refunds, lambda o: day(o[3]) != "2026-11-14")


def berlin_late(orders, items, payments, refunds):
    """Berlin's file stops after 5 December."""
    return keep(orders, items, payments, refunds, lambda o: o[1] != "Berlin" or day(o[3]) <= "2026-12-05")


def in_cents(orders, items, payments, refunds):
    """Berlin's payments for 20 October arrive in cents."""
    hit = {o[0] for o in orders if o[1] == "Berlin" and day(o[3]) == "2026-10-20"}
    return orders, items, [(i, order, amount * 100 if order in hit else amount) for i, order, amount in payments], refunds


def refunds_missing(orders, items, payments, refunds):
    """The refunds for November orders don't arrive."""
    hit = {o[0] for o in orders if day(o[3]).startswith("2026-11")}
    return orders, items, payments, [r for r in refunds if r[1] not in hit]


def staff_flag_empty(orders, items, payments, refunds):
    """The staff test flag is empty for November."""
    return [(*o[:6], None if day(o[3]).startswith("2026-11") else o[6]) for o in orders], items, payments, refunds


def unknown_currency(orders, items, payments, refunds):
    """Five Berlin orders in October have a currency with no exchange rate."""
    hit = {o[0] for o in [o for o in orders if o[1] == "Berlin" and day(o[3]).startswith("2026-10")][:5]}
    return [(*o[:5], "CHF" if o[0] in hit else o[5], o[6]) for o in orders], items, payments, refunds


def orders_lost(orders, items, payments, refunds):
    """Six October orders are lost but their payments arrive."""
    hit = {o[0] for o in [o for o in orders if day(o[3]).startswith("2026-10")][10:16]}
    return [o for o in orders if o[0] not in hit], items, payments, refunds


def wrong_year(orders, items, payments, refunds):
    """Four orders from November are dated a year ahead."""
    hit = {o[0] for o in [o for o in orders if day(o[3]).startswith("2026-11") and o[4] == "paid" and not o[6]][5::40][:4]}
    return [(*o[:3], o[3] + timedelta(days=365), *o[4:]) if o[0] in hit else o for o in orders], items, payments, refunds


def a_little_low(orders, items, payments, refunds):
    """London's payments for one day in November are 10% too low."""
    hit = {o[0] for o in orders if o[1] == "London" and day(o[3]) == "2026-11-20"}
    return orders, items, [(i, order, round(amount * 0.9, 2) if order in hit else amount) for i, order, amount in payments], refunds


def keep(orders, items, payments, refunds, wanted):
    left = [o for o in orders if wanted(o)]
    ids = {o[0] for o in left}
    return left, *([row for row in table if row[place] in ids] for table, place in ((items, 0), (payments, 1), (refunds, 1)))


FAULTS = {
    "Payments loaded twice": loaded_twice, "A day is missing": day_missing, "Berlin's file is late": berlin_late, "One day is in cents": in_cents,
    "Refunds didn't arrive": refunds_missing, "Staff flag is empty": staff_flag_empty, "Unknown currency": unknown_currency,
    "Orders lost, payments kept": orders_lost, "Orders dated next year": wrong_year, "One day is 10% too low": a_little_low}


def damaged(name):
    return FAULTS[name](*make_rows())
