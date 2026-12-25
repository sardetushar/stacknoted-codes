"""Answer a question and keep a receipt: the query, the data version and the number."""
import json
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.lineage import lineage

from store import look_at


def answer(con, question, sql, load, asked, receipts):
    look_at(con, load)
    value = con.execute(sql).fetchone()[0]
    kept = Path(receipts).read_text(encoding="utf-8").splitlines() if Path(receipts).exists() else []
    receipt = dict(id=f"A-{len(kept) + 1:04}", asked=asked, question=question, sql=sql, load=load, value=str(value), columns=columns(sql, con))
    with open(receipts, "a", encoding="utf-8") as file:
        file.write(json.dumps(receipt) + "\n")
    return receipt


def columns(sql, con):
    """Every table column that this query's result is worked out from, including the ones it only filters on."""
    schema = {}
    for table, column, kind in con.execute("SELECT table_name, column_name, data_type FROM duckdb_columns() WHERE NOT internal").fetchall():
        schema.setdefault(table, {})[column] = kind
    tree = sqlglot.parse_one(sql, dialect="duckdb")
    into_result = {f"{node.source.name}.{node.name.split('.')[-1]}" for node in lineage(tree.selects[0].alias_or_name, sql, schema=schema, dialect="duckdb").walk() if isinstance(node.source, exp.Table)}
    names = {name: table for table in ("fx", "refunds", "payments", "orders") for name in schema[table]}
    filters = {f"{names[c.name]}.{c.name}" for where in tree.find_all(exp.Where) for c in where.find_all(exp.Column) if c.name in names}
    return dict(result=sorted(into_result), filters=sorted(filters))


def load_receipts(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]

