import unittest
from dataclasses import replace
from datetime import timedelta

from agent_status import Observation, classify, render
from demo import CHANGE, DRAFT, NOW, cases, replay


class StatusTests(unittest.TestCase):
    def test_agent_loop_and_public_response(self):
        expected = ["DEPLOYED", "PENDING", "FAILED"] + ["UNVERIFIED"] * 5
        for (label, row, options), target in zip(cases(), expected, strict=True):
            with self.subTest(label=label):
                draft, decision, reply = replay(row, **options)
                self.assertEqual(draft, DRAFT)
                self.assertEqual(decision, target)
                self.assertEqual(reply, render(CHANGE, target))
                self.assertNotIn("close the change.", reply)
                if target != "DEPLOYED":
                    self.assertNotIn("deployment succeeded", reply)

    def test_identity_state_and_time_boundaries(self):
        success = Observation(CHANGE, "succeeded", NOW)
        for row, expected in [
            (replace(success, change=replace(CHANGE, environment="prod")), "UNVERIFIED"),
            (replace(success, change=replace(CHANGE, change_id="CHG-9")), "UNVERIFIED"),
            (replace(success, read_at=NOW - timedelta(seconds=60)), "DEPLOYED"),
            (replace(success, read_at=NOW + timedelta(seconds=1)), "UNVERIFIED"),
            (replace(success, state="running"), "PENDING"),
            (replace(success, state="unrecognized"), "UNVERIFIED"),
            (None, "UNVERIFIED"),
        ]:
            with self.subTest(row=row):
                self.assertEqual(classify(CHANGE, row, NOW), expected)


if __name__ == "__main__":
    unittest.main()
