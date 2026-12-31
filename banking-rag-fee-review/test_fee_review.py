import unittest
from dataclasses import replace
from datetime import date
from fee_review import Statement, CATALOG, open_case, evidence, check_proposal
class FeeTest(unittest.TestCase):
    def test_date_boundary(self):
        march=Statement("ST-MAR","Basic",date(2026,3,31),60000)
        april=replace(march,ref="ST-APR",cycle_end=date(2026,4,1))
        question="Why the service charge?"
        old=evidence(open_case(march,CATALOG),question);new=evidence(open_case(april,CATALOG),question)
        self.assertEqual((old.clause_ref,old.outcome),("BASIC-1","waiver_condition_met"))
        self.assertEqual((new.clause_ref,new.outcome),("BASIC-2","waiver_condition_unmet"))
        self.assertEqual(check_proposal(old.model_dump_json(),new),"needs_review")
