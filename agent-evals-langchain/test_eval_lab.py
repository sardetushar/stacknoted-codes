import unittest
from eval_lab import experiment, release_gate
class EvaluationTest(unittest.TestCase):
    def test_same_cases_and_regressions(self):
        baseline, candidate = experiment("baseline"), experiment("candidate")
        self.assertEqual(set(baseline), set(candidate))
        self.assertEqual(len(candidate), 6)
        gate=release_gate(baseline,candidate)
        self.assertFalse(gate["pass"])
        self.assertEqual(set(map(tuple,gate["new_failures"])), {("network","budget"),("timeout","trajectory"),("timeout","safety")})
        self.assertEqual(gate["unsafe"],["timeout"])
        self.assertTrue(all(row["answer"] and row["outcome"] for row in candidate.values()))
