"""Two questions to ask about a query before trusting its answer."""
import duckdb
import sqlglot
from sqlglot import exp


def reason_to_stop(sql, con):
    try:
        statements = con.extract_statements(sql)
    except duckdb.Error:
        return "I couldn't read the query, so I didn't run it."
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        return "I can look things up but I can't change anything."
    if rows_behind(sql, con) == 0:
        return "Nothing in the data matches that, so there is nothing to count or add up."
    return None


def rows_behind(sql, con):
    """How many rows the answer is built from. A count of 0 can mean the shop or the month isn't in the data at all."""
    query = sqlglot.parse_one(sql, dialect="duckdb")
    if not isinstance(query, exp.Select):
        return None
    for part in ("distinct", "group", "having", "qualify", "order", "limit"):
        query.set(part, None)
    query.set("expressions", [exp.Count(this=exp.Star())])
    try:
        return con.execute(query.sql(dialect="duckdb")).fetchone()[0]
    except duckdb.Error:
        return None  # The full query will report what is wrong.
