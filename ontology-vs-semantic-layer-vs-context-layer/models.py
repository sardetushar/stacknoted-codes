"""The same six-order shop as an ontology with data, a dbt semantic layer and a context file."""
import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
from rdflib import RDF, Graph, Literal, Namespace

from shop import open_shop

HERE = Path(__file__).parent
SHOP = Namespace("https://example.com/shop#")


class Ontology:
    """The rules in ontology.ttl, with the shop's rows loaded as facts."""

    def __init__(self, con):
        self.graph = g = Graph().parse(HERE / "ontology.ttl")
        g.bind("", SHOP)
        for order, shop, email, day in con.execute("SELECT order_id, shop, customer_email, placed_at AT TIME ZONE 'Europe/London' FROM orders").fetchall():
            node = SHOP[f"order{order}"]
            g.add((node, RDF.type, SHOP.Order))
            g.add((node, SHOP.soldBy, SHOP[shop]))
            g.add((node, SHOP.placedBy, SHOP[f"customer_{email.split('@')[0]}"]))
            g.add((SHOP[f"customer_{email.split('@')[0]}"], SHOP.email, Literal(email)))
            g.add((node, SHOP.month, Literal(f"{day:%Y-%m}")))
        for order, sku in con.execute("SELECT order_id, sku FROM order_items").fetchall():
            item = SHOP[f"order{order}_{sku}"]
            g.add((SHOP[f"order{order}"], SHOP.contains, item))
            g.add((item, RDF.type, SHOP[sku.capitalize()]))
        for payment, order, amount in con.execute("SELECT * FROM payments").fetchall():
            g.add((SHOP[f"payment{payment}"], SHOP.paidFor, SHOP[f"order{order}"]))
            g.add((SHOP[f"payment{payment}"], SHOP.amount, Literal(amount)))
        for refund, order, amount in con.execute("SELECT * FROM refunds").fetchall():
            g.add((SHOP[f"refund{refund}"], SHOP.returns, SHOP[f"order{order}"]))
            g.add((SHOP[f"refund{refund}"], SHOP.amount, Literal(amount)))

    def ask(self, query):
        return [tuple(v.toPython() if isinstance(v, Literal) else v.fragment for v in row) for row in self.graph.query(query, initNs={"": SHOP})]

    def orders_containing(self, kind):
        """Follow 'is a kind of' as many steps as it takes: Chair, Seating, Furniture."""
        rows = self.ask(f"SELECT DISTINCT ?order {{ ?order :contains/a/rdfs:subClassOf* :{kind} }} ORDER BY ?order")
        return [int(order.removeprefix("order")) for (order,) in rows]


class SemanticLayer:
    """dbt builds the model, MetricFlow turns a metric name into SQL and runs it."""

    def __init__(self, work, late_feed=False):
        self.project, database = Path(work) / "dbt", Path(work) / "shop.duckdb"
        shutil.copytree(HERE / "dbt", self.project)
        open_shop(late_feed=late_feed, path=str(database)).close()
        self.env = {**os.environ, "SHOP_DB": str(database), "DBT_PROFILES_DIR": str(self.project), "PYTHONUTF8": "1"}
        code, output = self.run("dbt", "build")
        assert code == 0, output

    def run(self, program, *args):
        found = shutil.which(program, path=str(Path(sys.executable).parent)) or program
        done = subprocess.run([found, *args], cwd=self.project, env=self.env, capture_output=True, text=True, encoding="utf-8")
        return done.returncode, done.stdout + done.stderr

    def metric(self, name, month, orders=None, group_by="metric_time__month"):
        out = self.project / "answer.csv"
        out.unlink(missing_ok=True)
        args = ["query", "--metrics", name, "--group-by", group_by, "--csv", str(out)]
        where = [f"{{{{ TimeDimension('metric_time', 'month') }}}} = '{month}-01'"]
        if orders is not None:
            where.append(f"{{{{ Entity('order_id') }}}} in ({', '.join(map(str, orders))})")
        for condition in where:
            args += ["--where", condition]
        code, output = self.run("mf", *args)
        if code:
            raise LookupError(" ".join(output.split("Message:")[-1].split("Common issues")[0].split()))
        with open(out, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        return float(rows[0][name]) if rows else None


class Context:
    """Words, freshness and limits. It holds no orders and does no arithmetic."""

    def __init__(self, con):
        self.con, self.rules = con, yaml.safe_load((HERE / "context.yml").read_text(encoding="utf-8"))

    def term(self, word):
        for name, entry in self.rules["terms"].items():
            if word.lower() in (name, *entry["also_called"]):
                return entry
        return None

    def late_shops(self, month):
        return self.con.execute("""
            SELECT shop, strftime(loaded_through AT TIME ZONE 'UTC', '%Y-%m-%d') FROM loads
            WHERE loaded_through < (CAST($1 AS DATE) + INTERVAL 1 MONTH) AT TIME ZONE 'Europe/London' ORDER BY shop
        """, [f"{month}-01"]).fetchall()

    def may_show(self, column):
        return column not in self.rules["never_show"]
