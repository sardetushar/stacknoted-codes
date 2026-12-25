"""Three ways from a question to an answer, all using the same model."""
import csv
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal, get_args

import duckdb
from pydantic import BaseModel, Field, create_model

from shop import open_shop

HERE = Path(__file__).parent
TODAY = "Today is 15 December 2026."
RULES = """Rules for this shop:
- Revenue, also called sales, is payments minus refunds, in pounds.
- An order counts only when its status is 'paid' and is_test is false.
- Amounts are in the order's currency. Multiply by fx.to_gbp to get pounds.
- Months are cut in London time: placed_at AT TIME ZONE 'Europe/London'.
- An order can have several items, several payments and several refunds. Add each table up per order before you join it.
- Refunds belong to the month of the original order.
- Average order value is revenue divided by the number of orders that count."""


class Sql(BaseModel):
    sql: str = Field(description="One DuckDB SELECT that returns one row with one column: the answer")
    can_answer: bool = Field(description="False when these tables can't answer the question")


class Metric(BaseModel):
    metric: Literal["revenue", "orders", "refunds", "average_order_value"]
    first_month: str = Field(description="YYYY-MM")
    last_month: str = Field(description="YYYY-MM, the same as first_month for a single month")
    shop: Literal["all", "London", "Berlin"]
    highest_by: Literal["no", "shop", "month"] = Field(description="no, shop or month. Use shop or month only when the question asks which one is highest")
    can_answer: bool = Field(description="False when none of the metrics is exactly what the question asks for")


def schema_text(con):
    """Each table's definition and three sample rows, as in LangChain's SQL agent tutorial."""
    parts = []
    for table, created in con.execute("SELECT table_name, sql FROM duckdb_tables() ORDER BY table_oid").fetchall():
        rows = con.execute(f"SELECT * FROM {table} LIMIT 3")
        names = "\t".join(d[0] for d in rows.description)
        parts.append(f"{created}\n/*\n3 rows from {table} table:\n{names}\n" + "\n".join("\t".join(map(str, r)) for r in rows.fetchall()) + "\n*/")
    return "\n\n".join(parts)


class SqlRoute:
    schema = Sql

    def __init__(self, con, rules=""):
        con.execute("SET enable_external_access = false")  # Generated SQL can't touch files or the network.
        self.con = con
        self.prompt = f"You answer questions about an online shop by writing one DuckDB SQL query. {TODAY}\n\n{schema_text(con)}" + (f"\n\n{rules}" if rules else "")

    def run(self, plan):
        statements = self.con.extract_statements(plan.sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise ValueError("Write exactly one SELECT statement.")
        row = self.con.execute(plan.sql).fetchmany(2)
        if len(row) != 1:
            raise ValueError(f"The query returned {'no rows' if not row else 'more than one row'}. Return one row with one column.")
        return row[0]


class LayerRoute:
    """dbt defines the metrics. MetricFlow writes and runs the SQL."""
    schema = Metric
    prompt = f"""You answer questions about an online shop by choosing one metric. {TODAY}

Metrics:
- revenue: Payments on paid orders, minus refunds, in pounds, without staff tests. Also called sales.
- orders: Number of paid orders, without staff tests
- refunds: Money given back on paid orders, in pounds, by the month of the original order
- average_order_value: Revenue divided by the number of orders

Each metric can be limited to a range of months and to one shop."""

    def __init__(self, work):
        self.project, database = Path(work) / "dbt", Path(work) / "shop.duckdb"
        shutil.copytree(HERE / "dbt", self.project)
        open_shop(str(database)).close()
        self.env = {**os.environ, "SHOP_DB": str(database), "DBT_PROFILES_DIR": str(self.project), "PYTHONUTF8": "1"}
        self.command("dbt", "build")

    def command(self, program, *args):
        found = shutil.which(program, path=str(Path(sys.executable).parent)) or program
        done = subprocess.run([found, *args], cwd=self.project, env=self.env, capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            raise RuntimeError((done.stdout + done.stderr)[-1500:])

    @lru_cache(maxsize=None)
    def query(self, metric, first, last, shop, highest_by):
        out = self.project / "answer.csv"
        month = "{{ TimeDimension('metric_time', 'month') }}"
        args = ["query", "--metrics", metric, "--csv", str(out), "--where", f"{month} >= '{first}-01'", "--where", f"{month} <= '{last}-01'"]
        if shop != "all":
            args += ["--where", f"{{{{ Dimension('order_id__shop') }}}} = '{shop}'"]
        if highest_by != "no":
            args += ["--group-by", {"shop": "order_id__shop", "month": "metric_time__month"}[highest_by], "--order", f"-{metric}", "--limit", "1"]
        self.command("mf", *args)
        with open(out, encoding="utf-8") as f:
            rows = [row for row in csv.reader(f) if row]
        if len(rows) < 2:
            raise ValueError("The metric has no rows for that filter.")
        return tuple(rows[1])

    def run(self, plan):
        return self.query(plan.metric, plan.first_month, plan.last_month, plan.shop, plan.highest_by)


def judge_first(schema):
    """The same fields with can_answer moved to the front, so the model decides before it has written anything."""
    fields = schema.model_fields
    return create_model(schema.__name__, **{name: (fields[name].annotation, fields[name]) for name in sorted(fields, key=lambda n: n != "can_answer")})


def reply_format(schema):
    """Ollama uses the schema to restrict the reply but doesn't show it to the model, so the prompt has to describe it."""
    return "Reply in JSON with these fields:\n" + "\n".join(f"- {name}: {field.description or 'one of ' + ', '.join(get_args(field.annotation))}" for name, field in schema.model_fields.items())


def ask(model, route, question, first=False):
    """One attempt, plus one more if the database or MetricFlow returns an error."""
    schema = judge_first(route.schema) if first else route.schema
    messages, tokens = [("system", f"{route.prompt}\n\n{reply_format(schema)}"), ("human", question)], [0, 0]
    for attempt in (1, 2):
        reply = model.with_structured_output(schema, method="json_schema", include_raw=True).invoke(messages)
        used = getattr(reply["raw"], "usage_metadata", None) or {}
        tokens = [tokens[0] + used.get("input_tokens", 0), tokens[1] + used.get("output_tokens", 0)]
        plan = reply["parsed"]
        result = dict(plan=plan.model_dump() if plan else None, answer=None, error=None, attempts=attempt, tokens=tokens)
        if plan is None:
            result["error"] = "The reply didn't match the expected format."
        elif not plan.can_answer:
            return result
        else:
            try:
                return {**result, "answer": [str(v) for v in route.run(plan)]}
            except Exception as error:
                result["error"] = str(error)[:400]
        messages = messages[:2] + [("ai", str(reply["raw"].content)), ("human", f"That failed: {result['error']}\nTry again.")]
    return result
