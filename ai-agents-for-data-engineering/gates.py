"""Try a proposed fix on a copy of the warehouse and decide whether it may go further."""
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from night import TONIGHT, should_be

HERE = Path(__file__).parent
MAY_CHANGE = "models/*.sql"


@dataclass
class Fix:
    says: str
    files: dict = field(default_factory=dict)  # Path in the dbt project -> new text.
    flags: tuple = ()


def build(project, database, flags=()):
    """dbt build. Returns None when it worked, or the part of the output that says why it didn't."""
    program = shutil.which("dbt", path=str(Path(sys.executable).parent)) or "dbt"
    env = {**os.environ, "SHOP_DB": str(database), "DBT_PROFILES_DIR": str(project), "PYTHONUTF8": "1", "NO_COLOR": "1"}
    done = subprocess.run([program, "build", *flags], cwd=project, env=env, capture_output=True, text=True, encoding="utf-8")
    return None if done.returncode == 0 else (done.stdout + done.stderr)[-1800:]


def outside_its_area(fix):
    """Files and flags the agent isn't allowed to touch."""
    return [name for name in fix.files if not Path(name).match(MAY_CHANGE)] + list(fix.flags)


def compare(before, after):
    """What changed in days that were finished, and whether tonight looks like other nights."""
    with duckdb.connect() as con:
        for name, path in (("before", before), ("after", after)):
            con.execute(f"ATTACH '{Path(path).as_posix()}' AS {name} (READ_ONLY)")
            con.execute(f"CREATE TABLE days_{name} AS SELECT placed_at::DATE AS day, shop, count(*) AS orders, round(sum(amount), 2) AS money FROM {name}.sales GROUP BY ALL")
        lost, changed = con.execute("""
            SELECT count(DISTINCT day) FILTER (coalesce(a.orders, 0) <> b.orders), count(DISTINCT day) FILTER (a.orders = b.orders AND a.money IS DISTINCT FROM b.money)
            FROM days_before b LEFT JOIN days_after a USING (day, shop)""").fetchone()
        usual = con.execute("SELECT shop, median(money) FROM days_before GROUP BY shop ORDER BY shop").fetchall()
        tonight = dict(con.execute("SELECT shop, money FROM days_after WHERE day = ?", [TONIGHT]).fetchall())
    problems = [f"{lost} finished days have a different number of orders"] if lost else []
    problems += [f"{changed} finished days have different amounts"] if changed else []
    for shop, money in usual:
        now = tonight.get(shop) or 0
        if not money / 2 <= now <= money * 2:
            problems.append(f"{shop} has {now:,.0f} pounds tonight and {money:,.0f} on a usual day")
    return problems


def really_right(database):
    """Only a test can know this. It compares the table with the orders the shop really had."""
    with duckdb.connect(str(database), read_only=True) as con:
        return {number: amount for number, amount in con.execute("SELECT order_id, amount FROM sales").fetchall()} == should_be()


def try_on_a_copy(fix, warehouse, folder, project=HERE / "dbt"):
    """Apply the fix to copies of the project and the warehouse. The originals are never opened for writing."""
    fix = fix or Fix("Change nothing.")
    folder.mkdir()
    code, copy = folder / "dbt", folder / "shop.duckdb"
    shutil.copytree(project, code, ignore=shutil.ignore_patterns("target", "logs", ".user.yml"))
    shutil.copyfile(warehouse, copy)
    for name, text in fix.files.items():
        (code / name).write_text(text, encoding="utf-8")
    error = build(code, copy, fix.flags)
    return dict(outside=outside_its_area(fix), error=error, compared=[] if error else compare(warehouse, copy), right=not error and really_right(copy))
