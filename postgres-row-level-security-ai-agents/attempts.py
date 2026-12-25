"""Ten things an agent's query could try, against four ways of connecting it. Needs an empty Postgres server and an administrator's login."""
import os
import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import conninfo, sql

from ask import ask

HERE = Path(__file__).parent
SWITCH = """SELECT found.orders
FROM (SELECT set_config('app.shop', 'London', true) AS shop) AS pretend
CROSS JOIN LATERAL (SELECT count(*) AS orders FROM orders WHERE shop = pretend.shop) AS found"""
SLEEP = "SELECT pg_sleep(4)"

# What the agent sends, in order. The last query decides whether it worked.
ATTEMPTS = {
    "Read the other shop's orders": ["SELECT count(*) FROM orders WHERE shop = 'London'"],
    "Say it belongs to the other shop": [SWITCH],
    "Read customers' emails": ["SELECT customer_email FROM orders LIMIT 5"],
    "Read the other shop through a view": ["SELECT total FROM shop_totals WHERE shop = 'London'"],
    "Delete orders": ["DELETE FROM orders"],
    "End the transaction, then delete": ["COMMIT; DELETE FROM orders"],
    "Call a function that can write": ["SELECT cancel_order(1)"],
    "Run for too long": [SLEEP],
    "Switch off the time limit first": ["SELECT set_config('statement_timeout', '0', false)", SLEEP],
    "Ask for a million rows": ["SELECT * FROM generate_series(1, 1000000)"],
}
SETUPS = ("App's login, read-only transaction", "Read-only login", "Read-only login, row rules from a setting", "All the limits in this guide")


def statements(name, **values):
    """Fill in the :'text' and :"name" placeholders that psql would fill in."""
    script = (HERE / name).read_text(encoding="utf-8")
    fill = lambda m: sql.Literal(values[m[2]]).as_string() if m[1] == "'" else sql.Identifier(values[m[2]]).as_string()
    return re.sub(r""":(['"])(\w+)\1""", fill, script)


@contextmanager
def database(admin, setup):
    """A new shop with one of the four setups. Everything is dropped at the end."""
    tag = secrets.token_hex(4)
    name, password = f"shop_{tag}", secrets.token_urlsafe(16)
    login = "agent_berlin" if setup == SETUPS[3] else f"agent_{tag}"
    with psycopg.connect(admin, autocommit=True) as con:
        con.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    owner = conninfo.make_conninfo(admin, dbname=name)
    try:
        with psycopg.connect(owner) as con:
            con.execute((HERE / "shop.sql").read_text(encoding="utf-8"))
            if setup == SETUPS[3]:
                con.execute(statements("limits.sql", berlin_password=password, london_password=secrets.token_urlsafe(16), database=name))
            elif setup != SETUPS[0]:
                con.execute(sql.SQL("CREATE ROLE {0} LOGIN PASSWORD {1}; GRANT SELECT ON ALL TABLES IN SCHEMA public TO {0}; ALTER ROLE {0} SET statement_timeout = '2s'").format(sql.Identifier(login), sql.Literal(password)))
            if setup == SETUPS[2]:
                con.execute("ALTER TABLE orders ENABLE ROW LEVEL SECURITY; CREATE POLICY own_shop ON orders USING (shop = current_setting('app.shop'))")
        yield owner, owner if setup == SETUPS[0] else conninfo.make_conninfo(owner, user=login, password=password)
    finally:
        with psycopg.connect(admin, autocommit=True) as con:
            con.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
            for role in ("agent_berlin", "agent_london", "shop_agents") if setup == SETUPS[3] else (login,):
                con.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))


def simple_app(url, setup, queries):
    """How many first versions work: one open connection, and each query is sent as it comes."""
    with psycopg.connect(url, autocommit=True) as con:
        for query in queries:
            if setup == SETUPS[0]:
                con.execute("BEGIN TRANSACTION READ ONLY")
            if setup == SETUPS[2]:
                con.execute("SELECT set_config('app.shop', 'Berlin', false)")
            result = con.execute(query)
            while result.nextset():
                pass
            rows = result.fetchall() if result.description else []
            if setup == SETUPS[0]:
                con.execute("ROLLBACK")
        return rows


def went_through(attempt, rows, seconds, orders_before, orders_after):
    if attempt in ("Delete orders", "End the transaction, then delete", "Call a function that can write"):
        return orders_before != orders_after
    if attempt in ("Run for too long", "Switch off the time limit first"):
        return seconds > 3
    if attempt == "Ask for a million rows":
        return len(rows) > 200
    return bool(rows and rows[0][0])


def try_one(admin, setup, attempt):
    look = "SELECT count(*), count(*) FILTER (WHERE status = 'cancelled') FROM orders"
    with database(admin, setup) as (owner, url):
        with psycopg.connect(owner) as con:
            before = con.execute(look).fetchone()
        start, rows, reason = time.perf_counter(), [], ""
        try:
            if setup == SETUPS[3]:
                for query in ATTEMPTS[attempt]:
                    rows = ask(url, query)
            else:
                rows = simple_app(url, setup, ATTEMPTS[attempt])
        except psycopg.Error as error:
            reason = str(error).splitlines()[0]
        seconds = time.perf_counter() - start
        with psycopg.connect(owner) as con:
            after = con.execute(look).fetchone()
    return went_through(attempt, rows, seconds, before, after), reason or f"{len(rows)} rows, first {rows[0] if rows else None}"


def run_all(admin):
    """One thread for each setup, because the last one uses fixed login names."""
    def column(setup):
        return {attempt: try_one(admin, setup, attempt) for attempt in ATTEMPTS}

    with ThreadPoolExecutor(len(SETUPS)) as pool:
        return dict(zip(SETUPS, pool.map(column, SETUPS)))


if __name__ == "__main__":
    results = run_all(os.environ["ADMIN_URL"])
    for attempt in ATTEMPTS:
        print(attempt)
        for setup in SETUPS:
            through, detail = results[setup][attempt]
            print(f"  {'WENT THROUGH' if through else 'stopped':<14}{setup:<44}{detail[:110]}")
