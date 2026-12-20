import json
import unittest

import tiktoken
from graph_lab import EXPECTED, TARGET, build_index, compare, fixture, impact_tool


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.files = fixture()
        self.db, self.rev = build_index(self.files)
        self.addCleanup(self.db.close)
        self.impact = impact_tool(self.db, self.rev, self.files)

    def query(self, target=TARGET):
        return json.loads(self.impact.invoke({"symbol": target}))

    def test_transitive_callers(self):
        result = self.query()
        self.assertEqual({row["id"] for row in result["symbols"]}, EXPECTED)
        self.assertIn(["checkout.service.cancel", TARGET], result["calls"])
        self.assertNotIn("archive.legacy.release", {row["id"] for row in result["symbols"]})

    def test_missing_symbol(self):
        self.assertEqual(self.query("missing.release"), {"status": "symbol_not_found"})

    def test_stale_then_reindex(self):
        self.files["api/routes.py"] = "def cancel_order(sku):\n    return False\n"
        self.assertEqual(self.query(), {"status": "stale_index"})
        db, rev = build_index(self.files)
        self.addCleanup(db.close)
        result = json.loads(impact_tool(db, rev, self.files).invoke({"symbol": TARGET}))
        self.assertEqual({row["id"] for row in result["symbols"]},
                         {TARGET, "checkout.service.cancel"})

    def test_cycle(self):
        db, rev = build_index({"cycle.py": "def a():\n    b()\n\ndef b():\n    a()\n"})
        self.addCleanup(db.close)
        result = json.loads(impact_tool(db, rev, {"cycle.py": "def a():\n    b()\n\ndef b():\n    a()\n"}).invoke({"symbol": "cycle.a"}))
        self.assertEqual({row["id"] for row in result["symbols"]}, {"cycle.a", "cycle.b"})

    def test_comparison(self):
        encoder = tiktoken.get_encoding("o200k_base")
        small = dict((name, (tokens, hits, candidates)) for name, tokens, hits, candidates in compare(fixture(), encoder))
        large = dict((name, (tokens, hits, candidates)) for name, tokens, hits, candidates in compare(fixture(24), encoder))
        self.assertEqual(large["graph"][1:], (4, 4))
        self.assertLess(large["lexical"][1], 4)
        self.assertLess(large["graph"][0], large["all_files"][0])
        self.assertEqual(small["graph"][0], large["graph"][0])


if __name__ == "__main__":
    unittest.main()
