"""Three numbers, each defined once. The agent can choose one. It can't write its own."""
import json
from pathlib import Path

from load import MONTH

METRICS = {
    "revenue": ("sum(gbp)", "£{:,.2f}"),
    "orders": ("count(*)", "{:,.0f}"),
    "average order": ("avg(gbp)", "£{:,.2f}"),
}
RULE = "status = 'paid' AND NOT is_test"  # The same rule for all of them.


def query(metric, month, shops):
    names = ", ".join(f"'{shop}'" for shop in shops)
    return f"SELECT {METRICS[metric][0]} FROM orders WHERE {RULE} AND {MONTH} = '{month}' AND shop IN ({names})"


def answer(night, metric, month, shops, asked_by, question, receipts):
    """Run the query and write down what somebody needs to find the rows again."""
    sql = query(metric, month, shops)
    value = night.con.execute(sql).fetchone()[0] or 0
    path = Path(receipts)
    number = len(path.read_text(encoding="utf-8").splitlines()) + 1 if path.exists() else 1
    receipt = dict(id=f"A-{number:04}", asked_by=asked_by, question=question, sql=sql, files={shop: night.files[shop] for shop in shops}, value=round(float(value), 2))
    with open(path, "a", encoding="utf-8") as file:
        file.write(json.dumps(receipt) + "\n")
    return receipt, METRICS[metric][1].format(value)


def rows_behind(night, receipt, day=None):
    """The file and line of every row in an answer, largest amount first."""
    where = receipt["sql"].split(" WHERE ", 1)[1] + (f" AND placed_at::DATE = DATE '{day}'" if day else "")
    return night.con.execute(f"SELECT order_id, round(gbp, 2), file, line FROM orders WHERE {where} ORDER BY gbp DESC, order_id").fetchall()
