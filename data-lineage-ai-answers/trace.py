"""Walk back from a number to the rows it was added up from, using only its receipt."""
import sqlglot
from sqlglot import exp

from store import look_at


def replay(con, receipt):
    look_at(con, receipt["load"])
    return con.execute(receipt["sql"]).fetchone()[0]


def pieces(con, receipt, key="order_id"):
    """The share each order added, largest first. Works when the last step of the query is a single sum or count."""
    query = sqlglot.parse_one(receipt["sql"], dialect="duckdb")
    total = query.selects[0].unalias()
    if len(query.selects) != 1 or not isinstance(total, (exp.Sum, exp.Count)):
        raise ValueError("The last step isn't a single sum or count, so it can't be split into rows.")
    share = total.this if isinstance(total, exp.Sum) else exp.Literal.number(1)
    query.set("expressions", [exp.column(key), exp.alias_(share, "share")])
    look_at(con, receipt["load"])
    rows = con.execute(query.sql(dialect="duckdb")).fetchall()
    if round(sum(row[1] for row in rows), 2) != round(type(rows[0][1])(receipt["value"]), 2):
        raise ValueError("The rows don't add up to the answer.")
    return sorted(rows, key=lambda row: -abs(row[1]))


def source_rows(con, receipt, order_id):
    """The rows for one order as they were, with the file and line each came from."""
    look_at(con, receipt["load"])
    return [(table, *row) for table, value in (("orders", "status"), ("payments", "amount"), ("refunds", "amount"))
            for row in con.execute(f"SELECT {value}, file, line FROM {table} JOIN loads USING (load) WHERE order_id = ?", [order_id]).fetchall()]


def also_wrong(con, receipts, order_id):
    """Other answers that were given while the bad row was in use, with what they should have been."""
    latest = con.execute("SELECT max(load) FROM loads").fetchone()[0]
    found = []
    for receipt in receipts:
        if order_id in {row[0] for row in pieces(con, receipt)}:
            before, after = ({row[0]: row[1] for row in pieces_at(con, receipt, load)}.get(order_id) for load in (receipt["load"], latest))
            if before != after:
                found.append((receipt["id"], receipt["question"], before, after))
    return found


def pieces_at(con, receipt, load):
    look_at(con, load)
    return pieces(con, receipt | dict(load=load, value=str(con.execute(receipt["sql"]).fetchone()[0])))
