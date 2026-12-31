import unittest
from preflight import cases, gate, budget
class PreflightTest(unittest.TestCase):
    def test_six_cases(self):
        observed=[gate(*inputs).split(":")[0] for name,*inputs in cases]
        self.assertEqual(observed,["HOLD"]*5+["REHEARSE"])
    def test_unknown_generation(self):
        self.assertTrue(gate(35,36,True,budget(1,observed=2),1).startswith("HOLD"))
