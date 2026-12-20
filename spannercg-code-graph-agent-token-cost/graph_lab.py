"""Offline code-graph experiment; not the SpannerCG implementation."""
import ast
from hashlib import sha256
import json
import re
import sqlite3

from langchain_core.tools import tool
import tiktoken


TARGET = "inventory.stock.release"
EXPECTED = {TARGET, "checkout.service.cancel", "api.routes.cancel_order",
            "tests.test_cancel.test_cancel_order"}


def fixture(unrelated=0):
    files = {
        "inventory/stock.py": "def release(sku):\n    return sku != ''\n\ndef reserve(sku):\n    return sku != ''\n",
        "checkout/service.py": "from inventory.stock import release as release_item\nfrom audit.events import record\n\ndef cancel(sku):\n    result = release_item(sku)\n    record(sku)\n    return result\n",
        "audit/events.py": "def record(sku):\n    return {'event': 'cancel', 'sku': sku}\n",
        "api/routes.py": "from checkout.service import cancel\n\ndef cancel_order(sku):\n    return cancel(sku)\n",
        "tests/test_cancel.py": "from api.routes import cancel_order\n\ndef test_cancel_order():\n    assert cancel_order('A17')\n",
        "archive/legacy.py": "def release():\n    return 'previous software release'\n",
        "inventory/reports.py": "def report():\n    return {'release': 'report published'}\n",
    }
    for i in range(unrelated):
        files[f"analytics/job_{i:02}.py"] = (
            f"def summarize_{i}(rows):\n"
            "    return {'count': len(rows), 'values': sorted(rows)}\n"
        )
    return files


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def revision(files):
    return sha256(dump(files).encode()).hexdigest()


def build_index(files):
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE symbols(id TEXT PRIMARY KEY, path TEXT, body TEXT);
        CREATE TABLE calls(caller TEXT, callee TEXT, PRIMARY KEY(caller, callee));
    """)
    trees = {}
    functions = {}
    for path, source in sorted(files.items()):
        module = path.removesuffix(".py").replace("/", ".")
        tree = ast.parse(source)
        trees[module] = tree
        functions[module] = {
            node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
        }
        db.executemany("INSERT INTO symbols VALUES (?, ?, ?)", [
            (f"{module}.{name}", path, ast.get_source_segment(source, node))
            for name, node in functions[module].items()
        ])

    known = {row[0] for row in db.execute("SELECT id FROM symbols")}
    for module, tree in trees.items():
        names = {name: f"{module}.{name}" for name in functions[module]}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                for imported in node.names:
                    names[imported.asname or imported.name] = f"{node.module}.{imported.name}"
        for name, fn in functions[module].items():
            for call in ast.walk(fn):
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                    callee = names.get(call.func.id)
                    if callee in known:
                        db.execute("INSERT OR IGNORE INTO calls VALUES (?, ?)",
                                   (f"{module}.{name}", callee))
    return db, revision(files)


def impact_tool(db, indexed_revision, current_files):
    @tool
    def impact(symbol: str) -> str:
        """Find a fully qualified function and its transitive callers in the fixture."""
        if indexed_revision != revision(current_files):
            return dump({"status": "stale_index"})
        if db.execute("SELECT 1 FROM symbols WHERE id = ?", (symbol,)).fetchone() is None:
            return dump({"status": "symbol_not_found"})
        rows = db.execute("""
            WITH RECURSIVE affected(id) AS (
                SELECT ?
                UNION
                SELECT calls.caller FROM calls JOIN affected ON calls.callee = affected.id
            )
            SELECT symbols.id, symbols.path, symbols.body
            FROM symbols JOIN affected USING (id) ORDER BY symbols.id
        """, (symbol,)).fetchall()
        ids = {row[0] for row in rows}
        edges = [list(row) for row in db.execute("SELECT caller, callee FROM calls ORDER BY caller, callee")
                 if row[0] in ids and row[1] in ids]
        return dump({"status": "ok", "revision": indexed_revision[:12], "target": symbol,
                     "symbols": [{"id": i, "path": p, "body": b} for i, p, b in rows],
                     "calls": edges})
    return impact


def coverage_for_files(db, selected_paths):
    return {symbol for symbol, path in db.execute("SELECT id, path FROM symbols")
            if path in selected_paths}


def compare(files, encoder):
    db, rev = build_index(files)
    try:
        lexical = {p: body for p, body in files.items() if re.search(r"\brelease\b", body)}
        graph = impact_tool(db, rev, files).invoke({"symbol": TARGET})
        graph_ids = {row["id"] for row in json.loads(graph)["symbols"]}
        variants = [
            ("all_files", dump(files), coverage_for_files(db, files)),
            ("lexical", dump(lexical), coverage_for_files(db, lexical)),
            ("graph", graph, graph_ids),
        ]
        return [(name, len(encoder.encode(payload)), len(EXPECTED & ids), len(ids))
                for name, payload, ids in variants]
    finally:
        db.close()


if __name__ == "__main__":
    encoder = tiktoken.get_encoding("o200k_base")
    for count in (0, 24):
        files = fixture(count)
        print(f"Corpus: {len(files)} files (relevant functions: {len(EXPECTED)})")
        for name, tokens, hits, candidates in compare(files, encoder):
            print(f"{name:10} {tokens:4} payload tokens; {hits}/{len(EXPECTED)} relevant; {candidates} candidates")
    files = fixture()
    db, rev = build_index(files)
    impact = impact_tool(db, rev, files)
    result = json.loads(impact.invoke({"symbol": TARGET}))
    print("Affected:", ", ".join(row["id"] for row in result["symbols"]))
    files["api/routes.py"] = "def cancel_order(sku):\n    return False\n"
    print("After edit:", json.loads(impact.invoke({"symbol": TARGET}))["status"])
    db.close()
