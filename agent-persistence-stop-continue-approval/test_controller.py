import unittest

from controller import Sandbox, run


class ControllerTests(unittest.TestCase):
    def test_premature_finish(self):
        self.assertEqual(run(["finish", "patch", "verify"]), ("COMPLETE", ["patch", "verify"]))

    def test_transient(self):
        self.assertEqual(run(["patch", "patch", "verify"], service=Sandbox(transient_failures=1)),
                         ("COMPLETE", ["patch", "patch", "verify"]))

    def test_approval(self):
        service = Sandbox()
        self.assertEqual(run(["patch", "verify", "publish"], service=service, release_required=True),
                         ("WAIT_APPROVAL", ["patch", "verify"]))
        self.assertFalse(service.released)
        self.assertEqual(run(["publish"], service=service, release_required=True, release_approved=True),
                         ("COMPLETE", ["patch", "verify", "publish"]))

    def test_denial(self):
        self.assertEqual(run(["patch", "patch"], service=Sandbox(deny_patch=True)), ("DENIED", ["patch"]))

    def test_no_progress(self):
        self.assertEqual(run(["finish", "finish", "patch"]), ("NO_PROGRESS", []))

    def test_budget(self):
        self.assertEqual(run(["patch", "verify"], budget=1), ("BUDGET_EXHAUSTED", ["patch"]))

    def test_out_of_scope(self):
        self.assertEqual(run(["publish"], release_approved=True), ("OUT_OF_SCOPE", []))

    def test_no_proposal(self):
        self.assertEqual(run([]), ("NO_PROPOSAL", []))

    def test_success(self):
        self.assertEqual(run(["patch", "verify", "publish"]), ("COMPLETE", ["patch", "verify"]))


if __name__ == "__main__":
    unittest.main()
