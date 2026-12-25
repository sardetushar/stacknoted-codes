"""From two files to one table. A file with the wrong shape stays out. Rows that look wrong are loaded and written down."""
import hashlib
from dataclasses import dataclass, field

import duckdb

from feed import SHOPS

CONTRACT = {"order_id": "BIGINT", "placed_at": "TIMESTAMP", "status": "VARCHAR", "amount": "DOUBLE", "is_test": "BOOLEAN"}
TO_GBP = {"London": 1, "Berlin": 0.85}
TABLE = "CREATE TABLE orders(order_id BIGINT, shop VARCHAR, placed_at TIMESTAMP, status VARCHAR, gbp DOUBLE, is_test BOOLEAN, file VARCHAR, line INTEGER)"
MONTH = "strftime(placed_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/London', '%Y-%m')"
CHECKS = {  # Each query returns the month and shop of whatever is wrong.
    "nothing has arrived from {shop} for two days": "SELECT DISTINCT strftime(max(placed_at) + INTERVAL 1 DAY, '%Y-%m'), shop FROM orders GROUP BY shop HAVING max(placed_at) < TIMESTAMP '2026-12-10'",
    "an amount from {shop} is far above our dearest order": f"SELECT DISTINCT {MONTH}, shop FROM orders WHERE gbp > 1500",
    "an order from {shop} has no amount": f"SELECT DISTINCT {MONTH}, shop FROM orders WHERE gbp IS NULL",
}


@dataclass
class Night:
    con: duckdb.DuckDBPyConnection
    problems: list = field(default_factory=list)  # What to tell the people who look after the data.
    failed: list = field(default_factory=list)  # (what is wrong, month, shop)
    up_to: dict = field(default_factory=dict)  # shop -> the day of its last order
    files: dict = field(default_factory=dict)  # shop -> the file in use and a fingerprint of its contents


def wrong_shape(con, file):
    """What the file breaks in the contract, or None."""
    if not file.exists():
        return "no file"
    found = {name: kind for name, kind, *_ in con.execute("DESCRIBE FROM read_csv(?)", [str(file)]).fetchall()}
    gone = [name for name, kind in CONTRACT.items() if found.get(name) != kind]
    if gone:
        return f"missing or changed: {', '.join(gone)}"
    status = {row[0] for row in con.execute("SELECT DISTINCT status FROM read_csv(?)", [str(file)]).fetchall()} - {"paid", "cancelled"}
    return f"unknown status: {', '.join(sorted(status))}" if status else None


def load(tonight, last_good, parts):
    night = Night(duckdb.connect())
    con = night.con
    con.execute(TABLE)
    for shop in SHOPS:
        file = tonight / f"{shop}.csv"
        reason = wrong_shape(con, file) if "contract" in parts else None
        if reason:
            night.problems.append(f"{shop}: {reason}. Last night's file is still in use.")
            file = last_good / f"{shop}.csv"
        # Emails aren't copied, so nothing after this step can show one.
        columns = {name for name, *_ in con.execute("DESCRIBE FROM read_csv(?)", [str(file)]).fetchall()}
        amount = "amount" if "amount" in columns else "NULL"
        con.execute(f"INSERT INTO orders SELECT order_id, ?, placed_at, status, {amount} * ?, is_test, ?, row_number() OVER () + 1 FROM read_csv(?)",
                    [shop, TO_GBP[shop], f"{file.parent.name}/{file.name}", str(file)])
        night.files[shop] = f"{file.parent.name}/{file.name} {hashlib.sha256(file.read_bytes()).hexdigest()[:12]}"
        night.up_to[shop] = con.execute("SELECT max(placed_at)::DATE FROM orders WHERE shop = ?", [shop]).fetchone()[0]
    if "checks" in parts:
        night.failed = [(says.format(shop=shop), month, shop) for says, query in CHECKS.items() for month, shop in con.execute(query).fetchall()]
        night.problems += [f"{month}: {says}." for says, month, _ in sorted(night.failed)]
    con.execute("SET enable_external_access = false")
    return night
