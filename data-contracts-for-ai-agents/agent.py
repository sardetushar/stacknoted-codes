"""A small agent that answers one question from one sales file."""
from pathlib import Path

import duckdb
import yaml
from pydantic import BaseModel

CONTRACT = Path(__file__).with_name("contract.yaml")


class Sql(BaseModel):
    sql: str


def open_file(file):
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.read_csv(str(file)).create("sales")
    con.execute("SET enable_external_access = false")  # The query is written by a model.
    return con


def what_it_sees(con):
    """The columns that are in the file today, with three rows."""
    columns = "\n".join(f"  {name} {kind}" for name, kind, *_ in con.execute("DESCRIBE sales").fetchall())
    rows = "\n".join("  " + ", ".join(map(str, row)) for row in con.execute("SELECT * FROM sales LIMIT 3").fetchall())
    return f"Table sales has these columns:\n{columns}\n\nFirst three rows:\n{rows}"


def what_the_contract_says(contract=CONTRACT):
    terms = yaml.safe_load(Path(contract).read_text(encoding="utf-8"))
    table = terms["schema"][0]
    lines = [table["description"] + ".", terms["context"]["instructions"].strip()]
    lines += [f"Rule: {rule['constraint']}" for rule in terms["context"]["constraints"]]
    lines += [f"{column['name']}: {column['description']}" for column in table["properties"] if "description" in column]
    return "\n".join(lines)


def ask(model, question, con, contract=None):
    prompt = "\n\n".join(filter(None, [
        "Today is 15 December 2026. You answer questions about an online shop from one DuckDB table.",
        what_it_sees(con),
        contract and f"The team that sends this data wrote these notes:\n{contract}",
        'Write one DuckDB SELECT that returns a single row with a single column. Reply in JSON with one field, "sql".']))
    reply = model.with_structured_output(Sql, method="json_schema", include_raw=True).invoke([("system", prompt), ("human", question)])["parsed"]
    if reply is None:
        return None, None
    try:
        rows = con.execute(reply.sql).fetchmany(2)
    except duckdb.Error as error:
        return f"error: {str(error).splitlines()[0]}", reply.sql
    return (rows[0][0] if len(rows) == 1 and len(rows[0]) == 1 else None), reply.sql
