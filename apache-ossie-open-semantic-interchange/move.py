"""Take eight metrics from dbt to Apache Ossie, back to dbt and on to OrionBelt, and compare the numbers."""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import yaml

from shop import open_shop

HERE = Path(__file__).parent
TABLE = "order_revenue"
BY_MONTH = ["revenue", "orders", "average_order_value", "largest_order", "median_order", "berlin_revenue", "revenue_change"]
SO_FAR = "revenue_month_to_date"
MONTH, DAY = "2026-11-01", "2026-11-15"


def run(*command, cwd, database=None):
    """Run a command that came with the installed packages. Returns everything it printed."""
    program = shutil.which(command[0], path=str(Path(sys.executable).parent)) or command[0]
    env = {**os.environ, "PYTHONUTF8": "1", "SHOP_DB": str(database), "DBT_PROFILES_DIR": str(cwd), "NO_COLOR": "1"}
    done = subprocess.run([program, *map(str, command[1:])], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(done.stdout + done.stderr)
    return done.stdout + done.stderr


def warnings(printed):
    plain = re.sub(r"\x1b\[\d+m", "", printed)
    return list(dict.fromkeys(line.split("WARNING", 1)[1].lstrip("]: ") for line in plain.splitlines() if "WARNING" in line))


class Project:
    """A dbt project and its own copy of the shop, which has to be called shop.duckdb."""

    def __init__(self, folder):
        self.path, self.database = folder / "dbt", folder / "shop.duckdb"
        folder.mkdir()
        shutil.copytree(HERE / "dbt", self.path, ignore=shutil.ignore_patterns("target", "logs", ".user.yml"))
        open_shop(str(self.database)).close()
        self.printed = run("dbt", "build", cwd=self.path, database=self.database)

    def metrics(self):
        return [m["name"] for m in json.loads((self.path / "target/semantic_manifest.json").read_text(encoding="utf-8"))["metrics"]]

    def ask(self, metrics, grain, day):
        out = self.path / f"{grain}.csv"
        run("mf", "query", "--metrics", ",".join(metrics), "--group-by", f"metric_time__{grain}", "--csv", out, cwd=self.path, database=self.database)
        with open(out, encoding="utf-8") as file:
            row = next(row for row in csv.DictReader(file) if row[f"metric_time__{grain}"].startswith(day))
        return {name: float(row[name]) for name in metrics}

    def answers(self):
        here = self.metrics()
        return self.ask([m for m in BY_MONTH if m in here], "month", MONTH) | self.ask([SO_FAR], "day", DAY)


def orionbelt(ossie, database, work):
    """Convert to OrionBelt's own format, let OrionBelt write the SQL, and run it."""
    model = work / "shop.obml.yaml"
    printed = run("ossie-orionbelt", "ossie-to-obml", "-i", ossie, "-o", model, cwd=work)
    known = yaml.safe_load(model.read_text(encoding="utf-8"))
    known = {**known["measures"], **known.get("metrics", {})}
    answers = {}
    for grain, day, names in ((":month", MONTH, [m for m in BY_MONTH if m in known]), ("", DAY, [SO_FAR])):
        query = work / f"query{len(answers)}.yaml"
        query.write_text(yaml.safe_dump({"select": {"dimensions": [f"placed_on{grain}"], "measures": names}}), encoding="utf-8")
        sql = run("python", "-m", "orionbelt.cli.main", "compile", model, "-q", query, "-d", "duckdb", cwd=work)
        with duckdb.connect(str(database), read_only=True) as con:
            found = con.execute(sql)
            columns = [c[0] for c in found.description]
            row = next(dict(zip(columns, r)) for r in found.fetchall() if str(r[0]) == day)
        answers |= {name: float(row[name]) for name in names}
    return answers, [line.strip(" -") for line in printed.splitlines() if "LOSSY" in line]


def formulas(document):
    """Metric name and SQL, from the current format or from the older one dbt writes."""
    model = document["semantic_model"][0] if "semantic_model" in document else document
    return {m["name"]: m["expression"].get("sql") or m["expression"]["dialects"][0]["expression"] for m in model["metrics"]}


def twins(metrics):
    """Groups of metric names that share one formula. One of them has probably lost something."""
    names = {}
    for name, sql in metrics.items():
        names.setdefault(sql, []).append(name)
    return [group for group in names.values() if len(group) > 1]


def measure(work):
    first = Project(work / "first")
    ossie = work / "shop.ossie.yaml"
    said = run("ossie-dbt", "msi-to-ossie", "-i", first.path / "target/semantic_manifest.json", "-o", ossie, "--model-name", "shop", cwd=work)
    second = work / "back"
    shutil.copytree(work / "first", second)
    back = Project.__new__(Project)
    back.path, back.database = second / "dbt", second / "shop.duckdb"
    run("ossie-dbt", "ossie-to-msi", "-i", ossie, "-o", back.path / "target/semantic_manifest.json", cwd=work)
    # dbt's table names arrive with quotation marks, and OrionBelt then looks for a table with the marks in its name.
    fixed = work / "fixed.ossie.yaml"
    fixed.write_text(ossie.read_text(encoding="utf-8").replace(f'\'"shop"."main"."{TABLE}"\'', f"shop.main.{TABLE}"), encoding="utf-8")
    with ThreadPoolExecutor(3) as pool:
        jobs = pool.submit(first.answers), pool.submit(back.answers), pool.submit(orionbelt, fixed, work / "back/shop.duckdb", work)
        dbt, again, (orion, orion_said) = (job.result() for job in jobs)
    own = json.loads((first.path / "target/osi_document.json").read_text(encoding="utf-8"))
    return dict(
        dbt=dbt, back_in_dbt=again, orionbelt=orion, converter_said=warnings(said), orionbelt_said=orion_said, dbt_said=warnings(first.printed),
        ossie=formulas(yaml.safe_load(ossie.read_text(encoding="utf-8"))), dbt_own=formulas(own), dbt_own_version=own["version"])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        result = measure(Path(folder))
    Path(sys.argv[1] if len(sys.argv) > 1 else "results.json").write_text(json.dumps(result, indent=1), encoding="utf-8", newline="\n")
    show = lambda value: "not there" if value is None else f"{value:,.2f}"
    print(f"{'November 2026':<24}{'dbt':>12}{'back in dbt':>14}{'OrionBelt':>12}")
    for name in [*BY_MONTH, SO_FAR]:
        print(f"{name:<24}{show(result['dbt'][name]):>12}{show(result['back_in_dbt'].get(name)):>14}{show(result['orionbelt'].get(name)):>12}")
    print("(revenue_month_to_date is for 15 November)")
    for who, key in (("ossie-dbt", "converter_said"), ("ossie-orionbelt", "orionbelt_said"), ("dbt build", "dbt_said")):
        print(f"\n{who} warned:", *(f"  {line}" for line in result[key]), sep="\n")
    print(f"\ndbt's own file, format {result['dbt_own_version']}:", *(f"  {name}: {result['dbt_own'][name]}" for name in ("berlin_revenue", SO_FAR, "revenue_change")), sep="\n")
