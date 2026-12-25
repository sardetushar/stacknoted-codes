"""A shop's tables that remember which file and line every row came from, and never overwrite an old row."""
from collections import defaultdict
from datetime import datetime, timedelta

import duckdb

from shop import make_rows

SCHEMA = """
CREATE TABLE loads(load INTEGER PRIMARY KEY, file VARCHAR, arrived TIMESTAMP);
CREATE TABLE all_orders(order_id INTEGER, shop VARCHAR, placed_at TIMESTAMPTZ, status VARCHAR, currency VARCHAR, is_test BOOLEAN, load INTEGER, line INTEGER);
CREATE TABLE all_payments(payment_id INTEGER, order_id INTEGER, amount DECIMAL(10,2), load INTEGER, line INTEGER);
CREATE TABLE all_refunds(refund_id INTEGER, order_id INTEGER, amount DECIMAL(10,2), load INTEGER, line INTEGER);
CREATE TABLE fx(currency VARCHAR, to_gbp DECIMAL(6,4));
INSERT INTO fx VALUES ('GBP', 1), ('EUR', 0.85);
"""
KEYS = {"orders": "order_id", "payments": "payment_id", "refunds": "refund_id"}
MISTYPED = 100  # A lamp for 45 euros that arrives as 4,500.


def build():
    """One file for each shop and day. One payment has a slipped decimal point, and a later file corrects it."""
    orders, _, payments, refunds = make_rows()
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.execute(SCHEMA)
    files = defaultdict(lambda: defaultdict(list))
    home = {o[0]: (f"{o[3]:%Y-%m-%d}", o[1]) for o in orders}
    for i, shop, _, placed, status, currency, test in orders:
        files[home[i]]["orders"].append((i, shop, placed, status, currency, test))
    for row in payments:
        files[home[row[1]]]["payments"].append(row)
    for row in refunds:
        files[home[row[1]]]["refunds"].append(row)
    wrong = next(p for p in payments if home[p[1]] > ("2026-11-15", "") and home[p[1]][1] == "Berlin" and p[2] == 45 and orders[p[1] - 1][4] == "paid" and not orders[p[1] - 1][6])
    for number, (day, shop) in enumerate(sorted(files), 1):
        tables = files[day, shop]
        tables["payments"] = [(i, o, amount * MISTYPED if i == wrong[0] else amount) for i, o, amount in tables["payments"]]
        add(con, number, f"{shop.lower()}-{day}.csv", datetime.fromisoformat(day) + timedelta(days=1, hours=2), tables)
    add(con, number + 1, "berlin-corrections-2026-12-14.csv", datetime(2026, 12, 14, 9), {"payments": [wrong]})
    return con, wrong


def add(con, load, file, arrived, tables):
    con.execute("INSERT INTO loads VALUES (?, ?, ?)", [load, file, arrived])
    line = 1  # Line 1 holds the column names.
    for name, rows in tables.items():
        for row in rows:
            line += 1
            con.execute(f"INSERT INTO all_{name} VALUES ({', '.join('?' * (len(row) + 2))})", [*row, load, line])


def look_at(con, load):
    """Point the names orders, payments and refunds at the data as it was after this load."""
    con.execute(f"CREATE SCHEMA IF NOT EXISTS load_{load:d}")
    for table, key in KEYS.items():
        con.execute(f"""CREATE OR REPLACE VIEW load_{load:d}.{table} AS SELECT * FROM main.all_{table} WHERE load <= {load:d}
                        QUALIFY row_number() OVER (PARTITION BY {key} ORDER BY load DESC) = 1""")
    con.execute(f"SET search_path = 'load_{load:d},main'")


def load_on(con, day):
    """The last load that had arrived by the end of this day."""
    return con.execute("SELECT max(load) FROM loads WHERE arrived < ?", [datetime.fromisoformat(day) + timedelta(days=1)]).fetchone()[0]
