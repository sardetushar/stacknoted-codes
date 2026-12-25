"""The copy of the shop the agent works on: no emails in it, and nothing can be changed."""
import duckdb


def make_copy(shop, path):
    shop.execute(f"ATTACH '{path}' AS agent")
    shop.execute("""CREATE OR REPLACE TEMP TABLE stand_ins AS
        SELECT customer_email, 'customer ' || row_number() OVER () AS stand_in
        FROM (SELECT DISTINCT customer_email FROM orders ORDER BY random())""")
    shop.execute("""CREATE TABLE agent.orders AS
        SELECT orders.* REPLACE (stand_in AS customer_email) FROM orders JOIN stand_ins USING (customer_email)""")
    for table in ("order_items", "payments", "refunds", "fx"):
        shop.execute(f"CREATE TABLE agent.{table} AS FROM {table}")
    shop.execute("DETACH agent")


def open_copy(path):
    con = duckdb.connect(str(path), read_only=True)
    con.execute("SET TimeZone = 'UTC'")
    con.execute("SET enable_external_access = false")  # No files, no other databases.
    con.execute("SET lock_configuration = true")  # And no query can switch that back on.
    return con
