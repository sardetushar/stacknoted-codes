"""Two tools an agent could be given: the usual schema lookup, and one that answers a single defined question."""
from langchain.tools import tool

from ready import CARD, gaps
from shop import open_shop


def schema_tool(con):
    """The table text and three sample rows, in the format of LangChain's SQL agent tutorial."""

    @tool
    def sql_db_schema(table_names: str) -> str:
        """Input is a comma-separated list of tables, output is the schema and sample rows for those tables."""
        parts = []
        for table in (name.strip() for name in table_names.split(",")):
            created = con.execute("SELECT sql FROM duckdb_tables() WHERE table_name = ?", [table]).fetchone()
            if not created:
                parts.append(f"Error: {table!r} not found in database")
                continue
            rows = con.execute(f'SELECT * FROM "{table}" LIMIT 3')
            names = [d[0] for d in rows.description]
            body = "\n".join("\t".join(str(v) for v in row) for row in rows.fetchall())
            parts.append(created[0] + f"\n/*\n3 rows from {table} table:\n" + "\t".join(names) + "\n" + body + "\n*/")
        return "\n\n".join(parts)

    return sql_db_schema


def described_schema(con, card=CARD):
    """The same tables with the written rules beside each column, and without hidden columns."""

    @tool
    def describe_tables(table_names: str) -> str:
        """Input is a comma-separated list of tables, output is their columns and the rules for using them."""
        lines = []
        for table in (name.strip() for name in table_names.split(",")):
            lines.append(table + (f": {card['repeats'][table]}" if table in card["repeats"] else ""))
            columns = con.execute("""
                SELECT column_name, data_type FROM duckdb_columns()
                WHERE NOT internal AND table_name = ? ORDER BY column_index
            """, [table]).fetchall()
            for column, kind in columns:
                if f"{table}.{column}" in card["hidden"]:
                    continue
                values = "; ".join(f"{value} = {meaning}" for value, meaning in card["values"].get(column, {}).items())
                note = card["units"].get(f"{table}.{column}") or values
                lines.append(f"  {column} {kind}" + (f"  -- {note}" if note else ""))
        return "\n".join(lines)

    return describe_tables


def revenue_tool(con, card=CARD):
    @tool
    def monthly_revenue(month: str) -> dict:
        """Revenue for one month, written YYYY-MM, as finance defines it. Says why when it can't answer."""
        missing = gaps(con, card, month)
        if missing:
            return {"answer": None, "month": month, "why": missing}
        metric = card["metric"]
        value = con.execute(metric["query"], {"month": f"{month}-01"}).fetchone()[0]
        loaded = con.execute("SELECT strftime(min(loaded_through) AT TIME ZONE 'UTC', '%Y-%m-%d %H:%M UTC') FROM loads").fetchone()[0]
        return {"answer": f"{value:.2f} GBP", "month": f"{month}, {metric['month_cut_in']}", "counts": metric["counts"],
                "subtracts": metric["subtracts"], "definition": f"revenue v{metric['version']}", "loaded_through": loaded}

    return monthly_revenue


if __name__ == "__main__":
    import json

    con = open_shop()
    con.execute("COMMENT ON COLUMN orders.placed_at IS 'Months are cut in London time'")
    print(schema_tool(con).invoke({"table_names": "orders"}), end="\n\n")
    print(described_schema(con).invoke({"table_names": "orders, order_items"}), end="\n\n")
    for late in (False, True):
        print(json.dumps(revenue_tool(open_shop(late_feed=late)).invoke({"month": "2026-11"}), indent=2))
