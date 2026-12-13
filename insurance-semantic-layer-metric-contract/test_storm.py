"""Run from this directory with python -m unittest -v."""

from dataclasses import replace
import sqlite3
import unittest

import storm


class StormTests(unittest.TestCase):
    def setUp(self):
        self.units = self.enterContext(storm.sample_ledgers())
        self.a, self.b = storm.collect(self.units, storm.revised)

    def test_replay_both_snapshots_in_either_order(self):
        for request, expected in [(storm.revised, (100000, 85000)),
                                  (storm.first, (120000, 105000))]:
            rows = storm.collect(self.units, request)
            self.assertEqual(storm.release(request, reversed(rows)), expected)

    def test_zero_payment_claim_survives(self):
        rows = self.units["B"].execute(storm.claim_view, vars(storm.revised))
        self.assertEqual(rows.fetchall(), [(1, 40000, 0), (2, 0, 0)])

    def test_posting_boundary_and_later_period(self):
        storm.load(self.units, "B", 4, 2, "P", 100, "2026-12-01")
        self.assertEqual(storm.local_result(self.units, "B", storm.revised), self.b)
        longer = replace(storm.revised, stop="2026-12-02")
        self.assertEqual(storm.local_result(self.units, "B", longer).paid, 40100)

    def test_offsetting_errors(self):
        wrong = [replace(self.a, paid=70000), replace(self.b, paid=30000)]
        self.assertEqual(sum(row.paid for row in wrong), 100000)
        with self.assertRaisesRegex(ValueError, "Ledger mismatch in A"):
            storm.release(storm.revised, wrong)

    def test_participation(self):
        with self.assertRaisesRegex(ValueError, "Incomplete group"):
            storm.release(storm.revised, [self.a])
        for extra in [self.a, replace(self.a, entity="C")]:
            with self.assertRaisesRegex(ValueError, "Duplicate or unknown unit"):
                storm.release(storm.revised, [self.a, self.b, extra])

    def test_stale_or_incompatible_input_even_if_amount_matches(self):
        for request in [storm.first, replace(storm.revised, metric="claims.paid.v2")]:
            with self.assertRaisesRegex(ValueError, "Incompatible snapshot"):
                storm.release(storm.revised, [replace(self.a, request=request), self.b])

    def test_unsupported_contract(self):
        with self.assertRaisesRegex(ValueError, "Unsupported contract"):
            storm.local_result(self.units, "A", replace(storm.first, currency="EUR"))
        with self.assertRaises(KeyError):
            storm.report(self.units, replace(storm.first, cutoff="2026-12-01"))

    def test_missing_or_mismatched_reversal(self):
        for original, claim, amount in [(99, 1, 40000), (1, 2, 40000), (1, 1, 5000)]:
            with self.assertRaisesRegex(ValueError, "Unmatched full reversal"):
                storm.load(self.units, "B", 4, claim, "VOID", amount,
                           "2026-11-30", original=original)

    def test_reversal_cannot_repeat(self):
        with self.assertRaises(sqlite3.IntegrityError):
            storm.load(self.units, "B", 4, 1, "VOID", 20000, "2026-12-02", original=2)

    def test_unknown_claim_or_duplicate_movement(self):
        for mid, claim in [(4, 99), (1, 1)]:
            with self.assertRaises(sqlite3.IntegrityError):
                storm.load(self.units, "B", mid, claim, "P", 1, "2026-11-29")

    def test_unknown_code_or_bad_amount(self):
        with self.assertRaises(KeyError):
            storm.load(self.units, "A", 3, 1, "P", 1, "2026-11-29")
        for amount in [0, -1, 0.5, True]:
            with self.assertRaisesRegex(ValueError, "positive whole amount"):
                storm.load(self.units, "A", 3, 1, "PAY", amount, "2026-11-29")

    def test_report_checks_recoveries_before_returning_data(self):
        result = storm.report(self.units, storm.revised)
        self.assertEqual(result["amount"], 100000)
        self.assertEqual(result["recoveries_excluded"], 15000)
        self.assertEqual(result["entities_received"], result["entities_expected"])
        storm.load(self.units, "A", 3, 1, "REC", 1, "2026-11-30")
        with self.assertRaisesRegex(ValueError, "Ledger mismatch in A"):
            storm.report(self.units, storm.revised)


if __name__ == "__main__":
    unittest.main()
