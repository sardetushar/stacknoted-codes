import unittest
from z3 import Int, Solver, Not, sat, unsat

from contract_lab import (
    bounds_cases, check_contract, inconsistent_case, overflow_cases, quota_cases,
)


class ContractTests(unittest.TestCase):
    def test_weak_quota(self):
        self.assertEqual(quota_cases()["quota/weak"], ("PROVED_IN_MODEL", {}))

    def test_strong_quota_counterexample(self):
        status, values = quota_cases()["quota/strong"]
        self.assertEqual(status, "COUNTEREXAMPLE")
        self.assertGreater(min(values["requested"], values["capacity"]), 0)

    def test_fixed_quota(self):
        self.assertEqual(quota_cases()["quota/fixed"], ("PROVED_IN_MODEL", {}))

    def test_inclusive_boundary(self):
        status, values = bounds_cases()["bounds/inclusive"]
        self.assertEqual(status, "COUNTEREXAMPLE")
        self.assertEqual(values["start"] + values["offset"], values["length"])

    def test_exclusive_boundary(self):
        self.assertEqual(bounds_cases()["bounds/exclusive"], ("PROVED_IN_MODEL", {}))

    def test_wraparound(self):
        status, values = overflow_cases()["overflow/unchecked"]
        self.assertEqual(status, "COUNTEREXAMPLE")
        self.assertGreater(values["left"] + values["right"], 255)

    def test_guard(self):
        self.assertEqual(overflow_cases()["overflow/guarded"], ("PROVED_IN_MODEL", {}))

    def test_fixed_overflow_witness(self):
        status, values = overflow_cases()["overflow/250+10"]
        self.assertEqual(status, "COUNTEREXAMPLE")
        self.assertEqual(values, {"left": 250, "right": 10})
        self.assertEqual((250 + 10) % 256, 4)

    def test_inconsistent_precondition(self):
        self.assertEqual(inconsistent_case(), ("INCONSISTENT_PRECONDITION", {}))

    def test_direct_vacuity(self):
        x = Int("x")
        solver = Solver()
        solver.add(x >= 0, x < 0, Not(x == 42))
        self.assertEqual(solver.check(), unsat)
        solver = Solver()
        solver.add(x >= 0, Not(x == 42))
        self.assertEqual(solver.check(), sat)
        self.assertEqual(check_contract([x >= 0], x == 42, [x])[0], "COUNTEREXAMPLE")


if __name__ == "__main__":
    unittest.main()
