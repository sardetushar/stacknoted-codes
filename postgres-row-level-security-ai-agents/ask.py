"""Run one query from a model, with a time limit and a row limit that the query can't change."""
import psycopg

SECONDS, ROWS = 2, 200


def ask(url, query):
    """The first 200 rows. Every call gets a new connection, so nothing a query sets is still there for the next one."""
    with psycopg.connect(url) as connection:
        connection.read_only = True
        with connection.transaction(force_rollback=True):
            connection.execute(f"SET LOCAL statement_timeout = '{SECONDS}s'")
            with connection.cursor(name="agent") as cursor:  # A named cursor holds one SELECT and sends rows in batches.
                cursor.execute(query)
                return cursor.fetchmany(ROWS)
