from contextlib import closing, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from constrained_enum import CHOICES, allowed_next, decode
from reranking_window import FUSED, PAIR_SCORES, rerank

ROOT = Path(__file__).resolve().parent
EXPECTED = json.loads((ROOT / "expected.json").read_text(encoding="utf8"))


def run_script(name):
    buffer = StringIO()
    with redirect_stdout(buffer):
        scope = runpy.run_path(str(ROOT / name), run_name="__main__")
    return scope, buffer.getvalue().splitlines()


class DocumentedExamples(unittest.TestCase):
    def test_all_five_match_the_articles(self):
        for filename, lines in EXPECTED.items():
            with self.subTest(filename=filename):
                self.assertEqual(run_script(filename)[1], lines)


class ReleaseCheckpoint(unittest.TestCase):
    def setUp(self):
        self.resume = run_script("release_checkpoint.py")[0]["resume"]
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db_path = Path(folder.name) / "checkpoint.db"
        with closing(sqlite3.connect(self.db_path)) as db:
            db.executescript("""
                CREATE TABLE checkpoint (
                  id INTEGER PRIMARY KEY, revision TEXT, approved_revision TEXT
                );
                CREATE TABLE releases (id INTEGER PRIMARY KEY, revision TEXT UNIQUE);
                INSERT INTO checkpoint VALUES (1, 'revision-b', 'revision-a');
            """)

    def test_stale_approval_cannot_release_either_revision(self):
        for revision in ("revision-a", "revision-b"):
            with self.subTest(revision=revision):
                self.assertEqual(self.resume(self.db_path, revision), "hold")
        with closing(sqlite3.connect(self.db_path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM releases").fetchone(), (0,))

    def test_retry_reads_existing_receipt(self):
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.execute("UPDATE checkpoint SET approved_revision='revision-b'")
        first = self.resume(self.db_path, "revision-b")
        self.assertEqual(first, self.resume(self.db_path, "revision-b"))
        with closing(sqlite3.connect(self.db_path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM releases").fetchone(), (1,))


class PrefixCache(unittest.TestCase):
    def setUp(self):
        scope, _ = run_script("prefix_cache.py")
        self.prefill = scope["prefill"]
        self.cache = scope["cache"]
        self.cache.clear()
        self.tokens = scope["stable"] + ("return", "policy")

    def test_cold_then_warm(self):
        self.assertEqual(self.prefill("A", "tenant", "v1", self.tokens), (0, 8))
        self.assertEqual(self.prefill("A", "tenant", "v1", self.tokens), (8, 0))

    def test_namespace_differences_are_cold(self):
        self.prefill("A", "tenant", "v1", self.tokens)
        for worker, tenant, model in (("B", "tenant", "v1"),
                                      ("A", "other", "v1"),
                                      ("A", "tenant", "v2")):
            with self.subTest(worker=worker, tenant=tenant, model=model):
                self.assertEqual(self.prefill(worker, tenant, model, self.tokens), (0, 8))

    def test_incomplete_block_is_recomputed(self):
        short = self.tokens[:7]
        self.prefill("A", "tenant", "v1", short)
        self.assertEqual(self.prefill("A", "tenant", "v1", short), (6, 1))

    def test_cold_after_eviction(self):
        self.prefill("A", "tenant", "v1", self.tokens)
        self.cache.clear()
        self.assertEqual(self.prefill("A", "tenant", "v1", self.tokens), (0, 8))


class ModelRouting(unittest.TestCase):
    def setUp(self):
        scope, _ = run_script("model_routing.py")
        self.run_policy = scope["run"]
        self.cases = {row[0]: row for row in scope["cases"]}

    def test_restricted_case_has_no_inference(self):
        for policy in ("small", "large", "route"):
            self.assertEqual(self.run_policy(policy, self.cases["restricted case"])[1:],
                             (None, 0, 0, "review"))

    def test_escalation_counts_both_calls(self):
        self.assertEqual(self.run_policy("route", self.cases["unknown code"])[1:],
                         (True, 6, 520, "small + large"))

    def test_validator_can_accept_a_wrong_answer(self):
        self.assertEqual(self.run_policy("route", self.cases["regional rule"])[1:],
                         (False, 1, 120, "small"))


class HybridRetrieval(unittest.TestCase):
    def setUp(self):
        self.scope, _ = run_script("hybrid_retrieval.py")

    def test_wrong_product_family_is_excluded(self):
        eligible = self.scope["eligible"]
        self.assertNotIn("legacy", eligible)
        self.assertEqual(self.scope["bm25"]("E47", eligible), ["belt"])

    def test_dense_can_fill_an_empty_lexical_result(self):
        self.assertEqual(self.scope["fuse"]([], ["thermal", "belt"]),
                         ["thermal", "belt"])

    def test_shortlist_depth_limits_reranking(self):
        self.assertEqual(rerank(FUSED, PAIR_SCORES, 1), ["cooling"])
        self.assertEqual(rerank(FUSED, PAIR_SCORES, 2), ["thermal", "cooling"])

    def test_empty_depth_is_rejected(self):
        with self.assertRaises(ValueError):
            rerank(FUSED, PAIR_SCORES, 0)


class StructuredOutputs(unittest.TestCase):
    def setUp(self):
        scope, _ = run_script("procurement_contract.py")
        self.inspect = scope["inspect"]
        self.item = scope["item"]

    def test_illegal_character_cannot_win(self):
        self.assertEqual(allowed_next('"', CHOICES), ("q", "r"))
        result = decode(CHOICES, {"!": 100, "q": 1, "r": 2})
        self.assertIn(result, CHOICES)
        self.assertEqual(json.loads(result), "review")

    def test_incompatible_prefix_and_empty_grammar(self):
        self.assertEqual(allowed_next('"x', CHOICES), ())
        with self.assertRaisesRegex(ValueError, "No valid continuation"):
            decode((), {})

    def test_shape_valid_but_wrong_price(self):
        text = json.dumps({**self.item, "unit_price_cents": 9900})
        self.assertEqual(self.inspect(text, True, 30000, "DOCK-01", 2),
                         "catalogue mismatch")

    def test_budget_boundary_and_permission(self):
        text = json.dumps(self.item)
        self.assertEqual(self.inspect(text, True, 25800, "DOCK-01", 2),
                         "ready for review")
        self.assertEqual(self.inspect(text, True, 25799, "DOCK-01", 2),
                         "approval required")
        self.assertEqual(self.inspect(text, False, 25800, "DOCK-01", 2),
                         "approval required")


if __name__ == "__main__":
    unittest.main()
