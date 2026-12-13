"""Reconcile two synthetic insurance ledgers using the Part 2 metric contract."""

import argparse
from contextlib import ExitStack, closing, contextmanager
import json
import sqlite3
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Request:
    cutoff: str
    event: str = "storm-7"
    metric: str = "claims.paid.v1"
    start: str = "2026-11-01"
    stop: str = "2026-12-01"
    currency: str = "USD"


@dataclass(frozen=True)
class Result:
    entity: str
    request: Request
    claims: int
    paid: int
    recovered: int


first = Request("2026-11-30")
revised = Request("2026-12-02")

codes = {
    "A": {"PAY": "payment", "REC": "recovery"},
    "B": {"P": "payment", "VOID": "reversal"},
}


def ledger():
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE claim(
            id INTEGER PRIMARY KEY, event TEXT NOT NULL
        ) STRICT;
        CREATE TABLE movement(
            id INTEGER PRIMARY KEY,
            claim_id INTEGER NOT NULL REFERENCES claim(id),
            kind TEXT NOT NULL CHECK (
                kind IN ('payment','reversal','recovery')),
            usd INTEGER NOT NULL,
            posted TEXT NOT NULL, known TEXT NOT NULL,
            original INTEGER UNIQUE REFERENCES movement(id),
            CHECK (
                (kind='reversal' AND usd<0 AND original IS NOT NULL)
                OR
                (kind!='reversal' AND usd>0 AND original IS NULL))
        ) STRICT;
    """)
    return db


def load(units, entity, mid, claim, code, amount, posted,
         known=None, original=None):
    db = units[entity]
    kind = codes[entity][code]
    known = known or posted
    if type(amount) is not int or amount <= 0:
        raise ValueError("Expected a positive whole amount")
    if kind == "reversal":
        parent = db.execute("""
            SELECT 1 FROM movement
            WHERE id=? AND claim_id=? AND kind='payment'
              AND usd=? AND posted<=? AND known<=?
        """, (original, claim, amount, posted, known)).fetchone()
        if not parent:
            raise ValueError("Unmatched full reversal")
        amount = -amount
    db.execute("INSERT INTO movement VALUES (?,?,?,?,?,?,?)",
               (mid, claim, kind, amount, posted, known, original))


@contextmanager
def sample_ledgers():
    """Open one isolated database per unit and close both even on failure."""
    with ExitStack() as stack:
        units = {name: stack.enter_context(closing(ledger())) for name in codes}
        for name, ids in {"A": [1], "B": [1, 2]}.items():
            units[name].executemany(
                "INSERT INTO claim VALUES (?, ?)",
                [(i, "storm-7") for i in ids])

        load(units, "A", 1, 1, "PAY", 60000, "2026-11-23")
        load(units, "B", 1, 1, "P",   40000, "2026-11-25")
        load(units, "B", 2, 1, "P",   20000, "2026-11-27")
        load(units, "A", 2, 1, "REC", 15000, "2026-11-28")
        load(units, "B", 3, 1, "VOID", 20000, "2026-11-30",
                     known="2026-12-02", original=2)
        yield units


claim_view = """
WITH cash AS (
    SELECT claim_id,
        SUM(CASE WHEN kind IN ('payment','reversal')
                 THEN usd ELSE 0 END) AS paid,
        SUM(CASE WHEN kind='recovery'
                 THEN usd ELSE 0 END) AS recovered
    FROM movement
    WHERE posted >= :start AND posted < :stop
      AND known <= :cutoff
    GROUP BY claim_id
)
SELECT c.id, COALESCE(paid,0), COALESCE(recovered,0)
FROM claim AS c LEFT JOIN cash ON cash.claim_id = c.id
WHERE c.event = :event
ORDER BY c.id
"""


def local_result(units, entity, request):
    if (request.metric, request.currency) != ("claims.paid.v1", "USD"):
        raise ValueError("Unsupported contract")
    rows = units[entity].execute(claim_view, vars(request)).fetchall()
    return Result(entity, request, len(rows),
                  sum(paid for _, paid, _ in rows),
                  sum(rec for _, _, rec in rows))


# Independently calculated controls: (claim count, paid USD, recovered USD).
controls = {
    first:   {"A": (1, 60000, 15000), "B": (2, 60000, 0)},
    revised: {"A": (1, 60000, 15000), "B": (2, 40000, 0)},
}


def release(request, results):
    expected = controls[request]
    seen = set()
    paid = recovered = 0
    for row in results:
        unit = row.entity
        if unit in seen or unit not in expected:
            raise ValueError("Duplicate or unknown unit")
        if row.request != request:
            raise ValueError("Incompatible snapshot or contract")
        if (row.claims, row.paid, row.recovered) != expected[unit]:
            raise ValueError("Ledger mismatch in " + unit)
        seen.add(unit)
        paid += row.paid
        recovered += row.recovered
    if seen != set(expected):
        raise ValueError("Incomplete group")
    return paid, paid - recovered


def collect(units, request):
    return [local_result(units, unit, request) for unit in units]


def report(units, request):
    """Only return a response after validating every participating unit."""
    rows = collect(units, request)
    paid, net = release(request, rows)
    return {
        "metric": request.metric,
        "event": request.event,
        "period": [request.start, request.stop],
        "known_through": request.cutoff,
        "currency": request.currency,
        "amount": paid,
        "recoveries_excluded": paid - net,
        "entities_received": len(rows),
        "entities_expected": len(controls[request]),
        "status": "reconciled",
    }


def rejects(reason, rows):
    try:
        release(revised, rows)
    except ValueError as error:
        if str(error) != reason:
            raise
    else:
        raise AssertionError("Unexpected release")


def demo(units):
    for request, expected in [(first, (120000, 105000)), (revised, (100000, 85000))]:
        amounts = release(request, collect(units, request))
        if amounts != expected:
            raise AssertionError("Unexpected close")
        print(request.cutoff, amounts)

    a, b = collect(units, revised)
    shifted = [replace(a, paid=70000), replace(b, paid=30000)]
    rejects("Ledger mismatch in A", shifted)
    rejects("Incomplete group", [a])
    rejects("Duplicate or unknown unit", [a, b, b])
    rejects("Incompatible snapshot or contract",
            [local_result(units, "A", first), b])

    load(units, "B", 4, 2, "P", 100, "2026-12-01")
    if release(revised, collect(units, revised)) != (100000, 85000):
        raise AssertionError("December payment included in November")
    print("Release checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the revised close as JSON")
    args = parser.parse_args()
    if sqlite3.sqlite_version_info < (3, 37, 0):
        parser.error("SQLite 3.37.0 or newer is required for STRICT tables")
    with sample_ledgers() as units:
        if args.json:
            print(json.dumps(report(units, revised), indent=2))
        else:
            demo(units)


if __name__ == "__main__":
    main()
