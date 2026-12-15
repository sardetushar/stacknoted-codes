"""Acceptance tests shared by the exercise and the reference implementation."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from claims import Conflict, Receipt, initialize, submit


class ClaimIntake(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "demo.db"
        initialize(self.path)

    def send(self, tenant="A", key="r-17", policy="P-4", amount=12500):
        return submit(self.path, tenant, key, policy, amount)

    def records(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("""
                SELECT tenant, request_key, policy, amount_cents
                FROM claims ORDER BY claim_id
            """).fetchall()

    def test_first_submission(self):
        self.assertEqual(self.send(), Receipt(1, True))
        self.assertEqual(self.records(), [("A", "r-17", "P-4", 12500)])

    def test_lost_reply(self):
        self.send()  # The receipt was lost after the commit.
        self.assertEqual(self.send(), Receipt(1, False))
        self.assertEqual(len(self.records()), 1)

    def test_changed_amount(self):
        self.send()
        with self.assertRaises(Conflict):
            self.send(amount=15000)
        self.assertEqual(self.records(), [("A", "r-17", "P-4", 12500)])

    def test_changed_policy(self):
        self.send()
        with self.assertRaises(Conflict):
            self.send(policy="P-9")
        self.assertEqual(self.send(), Receipt(1, False))

    def test_new_intent_same_details(self):
        self.send()
        self.assertEqual(self.send(key="r-18"), Receipt(2, True))
        self.assertEqual(len(self.records()), 2)

    def test_independent_tenants(self):
        self.send()
        self.assertEqual(self.send(tenant="B"), Receipt(2, True))
        self.assertEqual([r[0] for r in self.records()], ["A", "B"])

    def test_invalid_input_creates_no_row(self):
        for case in ({"tenant": ""}, {"key": " "}, {"policy": ""},
                     {"amount": True}, {"amount": -3}, {"amount": 0},
                     {"amount": 1.5}, {"amount": 2**63}):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.send(**case)
        self.assertEqual(self.records(), [])

    def race(self, amounts):
        start = Barrier(2, timeout=5)

        def worker(amount):
            start.wait()
            try:
                return self.send(amount=amount)
            except Conflict:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(worker, amounts))

    def test_concurrent_retries(self):
        self.assertCountEqual(self.race([12500, 12500]),
                              [Receipt(1, True), Receipt(1, False)])
        self.assertEqual(len(self.records()), 1)

    def test_concurrent_conflict(self):
        amounts = [12500, 15000]
        results = self.race(amounts)
        self.assertCountEqual(results, [Receipt(1, True), "conflict"])
        winner = amounts[results.index(Receipt(1, True))]
        self.assertEqual(self.records(), [("A", "r-17", "P-4", winner)])


if __name__ == "__main__":
    unittest.main()
