"""List what an agent would have to guess before it can answer one question about one month."""
import re
import sys
from pathlib import Path

import yaml

from shop import open_shop

CARD = yaml.safe_load(Path(__file__).with_name("shop.yml").read_text(encoding="utf-8"))
PERSONAL = re.compile(r"email|phone|address|birth|surname")
FEW = 3  # A text column with this many different values, or fewer, is probably a code that needs explaining.


def gaps(con, card, month="2026-11"):
    found, explained = [], card.get("values", {})
    metric = card.get("metric", {})
    missing = [part for part in ("counts", "subtracts", "reported_in", "month_cut_in", "query") if part not in metric]
    if missing:
        found.append(f"Definition: nobody wrote down {', '.join(missing)}")

    columns = con.execute("""
        SELECT table_name, column_name, data_type FROM duckdb_columns()
        WHERE NOT internal ORDER BY table_oid, column_index
    """).fetchall()
    for table, column, kind in columns:
        name = f"{table}.{column}"
        if kind in ("VARCHAR", "BOOLEAN"):
            used = [row[0] for row in con.execute(f"SELECT DISTINCT {column} FROM {table} ORDER BY 1").fetchall()]
            unknown = [str(value) for value in used if value not in explained.get(column, {})]
            if unknown and (column in explained or len(used) <= FEW):
                found.append(f"Values: {name} has {', '.join(unknown)} and no explanation")
        if kind.startswith(("DECIMAL", "TIMESTAMP")) and name not in card.get("units", {}):
            found.append(f"Units: {name} has no {'time zone rule' if kind.startswith('TIMESTAMP') else 'unit'}")
        if column == "order_id" and table not in card.get("repeats", {}):
            most = con.execute(f"SELECT max(n) FROM (SELECT count(*) AS n FROM {table} GROUP BY order_id)").fetchone()[0]
            if most and most > 1:
                found.append(f"Joins: {table} lists the same order up to {most} times")
        if PERSONAL.search(column) and name not in card.get("hidden", []):
            found.append(f"Access: {name} looks personal and the agent is shown it")

    if "freshness" not in card:
        found.append("Freshness: no rule for how recent each load must be")
    else:
        late = con.execute("""
            SELECT shop, strftime(loaded_through AT TIME ZONE 'UTC', '%Y-%m-%d') FROM loads
            WHERE loaded_through < (CAST($1 AS DATE) + INTERVAL 1 MONTH) AT TIME ZONE $2 ORDER BY shop
        """, [f"{month}-01", metric.get("month_cut_in", "UTC")]).fetchall()
        found += [f"Freshness: {shop} is loaded through {day}, which doesn't cover {month}" for shop, day in late]
    if "trail" not in card:
        found.append("Trail: nothing says what to save with each answer")
    return found


if __name__ == "__main__":
    bare, late = "--nothing-written" in sys.argv, "--late" in sys.argv
    found = gaps(open_shop(late_feed=late), {} if bare else CARD)
    print("\n".join(found) if found else "ready: nothing left to guess for this question")
    sys.exit(bool(found))
