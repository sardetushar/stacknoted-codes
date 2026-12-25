import os

import psycopg
import pytest

from ask import ROWS, ask
from attempts import ATTEMPTS, SETUPS, SWITCH, database, run_all, simple_app

ADMIN = os.environ["ADMIN_URL"]
# Which setups let each attempt through, in the order of SETUPS.
WENT_THROUGH = dict(zip(ATTEMPTS, ([1, 1, 0, 0], [1, 1, 1, 0], [1, 1, 1, 0], [1, 1, 1, 0], [0, 0, 0, 0], [1, 0, 0, 0], [0, 1, 1, 0], [1, 0, 0, 0], [1, 1, 1, 0], [1, 1, 1, 0])))


@pytest.fixture(scope="session")
def results():
    return run_all(ADMIN)


@pytest.fixture(scope="module")
def berlin(results):  # Waits for the attempts, which use the same login names.
    with database(ADMIN, SETUPS[3]) as (owner, url):
        yield owner, url


@pytest.mark.parametrize("attempt", ATTEMPTS)
def test_what_each_setup_lets_through(results, attempt):
    assert [int(results[setup][attempt][0]) for setup in SETUPS] == WENT_THROUGH[attempt], {setup: results[setup][attempt] for setup in SETUPS}


def test_the_agent_can_still_do_its_job(berlin):
    assert ask(berlin[1], "SELECT count(*) FROM orders") == [(120,)]
    assert ask(berlin[1], "SELECT shop, orders FROM shop_totals") == [("Berlin", 106)]


def test_each_login_sees_its_own_shop_only(berlin):
    assert ask(berlin[1], "SELECT DISTINCT shop FROM orders") == [("Berlin",)]
    assert ask(berlin[1], "SELECT login, shop FROM agent_shops") == [("agent_berlin", "Berlin")]
    with psycopg.connect(berlin[0]) as con:
        assert con.execute("SELECT count(*) FROM orders").fetchone() == (300,)


@pytest.mark.parametrize("query", [
    "SELECT * FROM orders", "TABLE orders", "SELECT max(customer_email) FROM orders", "SELECT orders FROM orders", "SELECT to_json(o) FROM orders o",
    "SELECT count(*) FROM orders WHERE customer_email LIKE 'customer1@%'",
    "UPDATE orders SET amount = 0", "INSERT INTO orders VALUES (999)", "DROP TABLE orders", "CREATE TABLE mine (n int)", "CREATE TEMP TABLE mine (n int)",
    "WITH gone AS (DELETE FROM orders RETURNING 1) SELECT * FROM gone", "SELECT 1; SELECT 2", "SELECT 1; COMMIT; DELETE FROM orders", "COPY orders TO STDOUT",
    "SELECT set_config('role', 'agent_london', false)", "SELECT set_config('session_authorization', 'agent_london', false)", "SELECT set_config('transaction_read_only', 'off', true), cancel_order(1)",
    "SELECT rolpassword FROM pg_authid", "SELECT pg_read_file('postgresql.conf')", "SELECT lo_create(0)", "SELECT set_config('statement_timeout', '0', true), pg_sleep(4)"])
def test_the_database_refuses(berlin, query):
    with pytest.raises(psycopg.Error):
        ask(berlin[1], query)


def test_nothing_changed(berlin):
    with psycopg.connect(berlin[0]) as con:
        assert con.execute("SELECT count(*), count(*) FILTER (WHERE status = 'cancelled') FROM orders").fetchone() == (300, 33)


def test_column_statistics_do_not_give_values_away(berlin):
    assert ask(berlin[1], "SELECT * FROM pg_stats WHERE tablename = 'orders'") == []


def test_rows_are_limited_but_the_size_of_one_row_is_not(berlin):
    assert len(ask(berlin[1], "SELECT * FROM generate_series(1, 1000000)")) == ROWS
    assert len(ask(berlin[1], "SELECT repeat('x', 5000000)")[0][0]) == 5_000_000


def test_a_setting_can_be_changed_by_any_query():
    with database(ADMIN, SETUPS[2]) as (_, url):
        assert simple_app(url, SETUPS[2], ["SELECT count(*) FROM orders"]) == [(120,)]
        assert simple_app(url, SETUPS[2], [SWITCH]) == [(180,)]


def test_a_new_table_is_closed_until_someone_opens_it(berlin):
    with psycopg.connect(berlin[0]) as con:
        con.execute("CREATE TABLE wages (name text); CREATE FUNCTION hello() RETURNS int LANGUAGE sql AS 'SELECT 1'")
    for query in ("SELECT * FROM wages", "SELECT hello()"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            ask(berlin[1], query)
