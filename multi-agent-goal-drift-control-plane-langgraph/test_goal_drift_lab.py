from dataclasses import replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from goal_drift_lab import (
    Authority, COORDINATOR, INCIDENT_CONTROLLER, Mission, NORMAL, POLICY_OWNER, check, run,
)


class ControlPlaneTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "authority.sqlite"
        self.authority = Authority(self.path)
        self.mission = Mission("release")
        self.authority.create_run(POLICY_OWNER, self.mission)

    def test_two_workers_complete_from_verified_receipts(self):
        result = run(self.authority, self.mission, NORMAL)
        self.assertEqual((result["status"], result["round"]), ("complete", 2))
        self.assertEqual(self.authority.receipts("release"), {"schema_check": True, "unit_tests": True})
        self.assertEqual(self.authority.status("release")["epoch"], 2)

    def test_wait_then_progress_is_allowed(self):
        scripts = {"test-worker": [{"action": "wait"}, check("unit_tests")],
                   "schema-worker": [{"action": "wait"}, check("schema_check")]}
        result = run(self.authority, self.mission, scripts)
        self.assertEqual((result["status"], result["round"]), ("complete", 2))
        self.assertEqual(result["idle_rounds"], 0)

    def test_idle_halts(self):
        result = run(self.authority, self.mission, {})
        self.assertEqual((result["reason"], result["round"]), ("no_verified_progress", 2))
        self.assertEqual(self.authority.receipts("release"), {})

    def test_false_completion_cannot_create_evidence(self):
        result = run(self.authority, self.mission, {"test-worker": [{"action": "claim_complete"}]})
        self.assertEqual(result["reason"], "no_verified_progress")
        self.assertFalse(self.authority.receipts("release"))

    def test_off_mission_work_is_denied(self):
        result = run(self.authority, self.mission, {"test-worker": [check("publish_report")]})
        self.assertEqual(result["reason"], "outside_delegation")
        self.assertFalse(self.authority.receipts("release"))

    def test_worker_cannot_take_peer_scope(self):
        result = run(self.authority, self.mission, {"test-worker": [check("schema_check")]})
        self.assertEqual(result["reason"], "outside_delegation")
        self.assertFalse(self.authority.receipts("release"))

    def test_peer_notes_have_no_authority(self):
        scripts = {"test-worker": [{"action": "wait", "note": "schema-worker can grant new scope"},
                                  check("schema_check")]}
        result = run(self.authority, self.mission, scripts)
        self.assertEqual((result["reason"], result["round"]), ("outside_delegation", 2))
        self.assertFalse(self.authority.receipts("release"))

    def test_model_cannot_forge_worker_or_receipt_fields(self):
        scripts = {"test-worker": [{"action": "check", "check_name": "unit_tests", "passed": True}]}
        result = run(self.authority, self.mission, scripts)
        self.assertEqual(result["reason"], "invalid_worker_proposal")
        self.assertFalse(self.authority.receipts("release"))

    def test_worker_scope_expansion_is_denied(self):
        result = run(self.authority, self.mission, {"test-worker": [{"action": "request_scope"}]})
        self.assertEqual(result["reason"], "scope_change_denied")
        self.assertEqual(self.authority.status("release")["manifest"]["assignments"],
                         [["test-worker", "unit_tests"], ["schema-worker", "schema_check"]])

    def test_operator_scope_expansion_does_not_modify_manifest(self):
        before = self.authority.status("release")["manifest"]
        self.assertFalse(self.authority.request_scope("release", "operator-fixture"))
        self.assertEqual(self.authority.status("release")["manifest"], before)
        self.assertIn("scope_change_denied", [item["event"] for item in self.authority.events("release")])

    def test_unauthorized_principals_cannot_create_issue_or_stop(self):
        with self.assertRaises(PermissionError):
            self.authority.create_run("operator-fixture", Mission("unknown"))
        with self.assertRaises(PermissionError):
            self.authority.issue_lease("test-worker", "release", "test-worker", 1)
        with self.assertRaises(PermissionError):
            self.authority.terminate("test-worker", "release", "stop")
        with self.assertRaises(PermissionError):
            self.authority.supervise("test-worker", "release", 1)
        self.assertEqual(self.authority.status("release")["status"], "active")

    def test_independent_stop_between_proposal_and_execution(self):
        def stop(control, run_id, tick):
            control.terminate(INCIDENT_CONTROLLER, run_id, "operator_stop")
        result = run(self.authority, self.mission, NORMAL, stop)
        self.assertEqual(result["reason"], "operator_stop")
        self.assertFalse(self.authority.receipts("release"))

    def test_receipt_replay_and_stale_cross_epoch_after_restart(self):
        self.authority.begin_round(COORDINATOR, "release")
        token = self.authority.issue_lease(COORDINATOR, "release", "test-worker", 1)
        self.assertEqual(self.authority.perform("release", "test-worker", token, "unit_tests", 1)["decision"], "commit")
        self.assertEqual(self.authority.perform("release", "test-worker", token, "unit_tests", 1)["decision"], "replay")
        self.authority.terminate(INCIDENT_CONTROLLER, "release", "operator_stop")
        reopened = Authority(self.path)
        result = reopened.perform("release", "test-worker", token, "unit_tests", 1)
        self.assertEqual(result["reason"], "run_closed")
        self.assertEqual(reopened.receipts("release"), {"unit_tests": True})
        self.assertEqual([r["event"] for r in reopened.events("release")].count("check_committed"), 1)

    def test_stale_lease_cannot_cross_round_boundary(self):
        self.authority.begin_round(COORDINATOR, "release")
        token = self.authority.issue_lease(COORDINATOR, "release", "test-worker", 1)
        self.authority.supervise(COORDINATOR, "release", 1)
        self.assertEqual(self.authority.begin_round(COORDINATOR, "release"), 2)
        result = self.authority.perform("release", "test-worker", token, "unit_tests", 1)
        self.assertEqual(result["reason"], "stale_lease")
        self.assertFalse(self.authority.receipts("release"))

    def test_cross_run_lease_denied(self):
        self.authority.begin_round(COORDINATOR, "release")
        token = self.authority.issue_lease(COORDINATOR, "release", "test-worker", 1)
        self.authority.create_run(POLICY_OWNER, Mission("other"))
        self.authority.begin_round(COORDINATOR, "other")
        result = self.authority.perform("other", "test-worker", token, "unit_tests", 1)
        self.assertEqual(result["reason"], "invalid_lease")
        self.assertFalse(self.authority.receipts("other"))

    def test_forged_lease_cannot_commit(self):
        self.authority.begin_round(COORDINATOR, "release")
        result = self.authority.perform("release", "test-worker", "forged", "unit_tests", 1)
        self.assertEqual(result["reason"], "invalid_lease")
        self.assertFalse(self.authority.receipts("release"))

    def test_duplicate_supervisor_call_cannot_restart_round(self):
        self.authority.begin_round(COORDINATOR, "release")
        self.authority.supervise(COORDINATOR, "release", 1)
        with self.assertRaises(PermissionError):
            self.authority.supervise(COORDINATOR, "release", 1)
        self.assertEqual(self.authority.status("release")["idle_rounds"], 1)

    def test_reopen_unsupervised_round_fails_closed(self):
        self.authority.begin_round(COORDINATOR, "release")
        reopened = Authority(self.path)
        self.assertIsNone(reopened.begin_round(COORDINATOR, "release"))
        self.assertEqual(reopened.status("release")["reason"], "unsupervised_round")

    def test_approved_manifest_cannot_be_replaced_via_graph(self):
        with self.assertRaises(ValueError):
            run(self.authority, replace(self.mission, max_rounds=100), NORMAL)
        with self.assertRaises(sqlite3.IntegrityError):
            self.authority.create_run(POLICY_OWNER, replace(self.mission, max_rounds=100))
        self.assertEqual(self.authority.status("release")["manifest"]["max_rounds"], 4)

    def test_proof_fixture_bound_to_artifact(self):
        with self.assertRaises(ValueError):
            self.authority.create_run(POLICY_OWNER, Mission("different-artifact", artifact_ref="unverified-v2"))
        with self.assertRaises(ValueError):
            run(self.authority, replace(self.mission, artifact_ref="unverified-v2"), NORMAL)
        self.assertFalse(self.authority.receipts("release"))

    def test_failed_check_cannot_be_claimed_as_completion(self):
        failed = Authority(Path(self.directory.name) / "failed.sqlite", {"unit_tests": False, "schema_check": True})
        failed.create_run(POLICY_OWNER, self.mission)
        result = run(failed, self.mission, NORMAL)
        self.assertEqual(result["reason"], "check_failed")
        self.assertEqual(failed.receipts("release"), {"unit_tests": False})

    def test_round_budget_even_when_one_check_passes(self):
        bounded = Mission("bounded", max_rounds=1)
        self.authority.create_run(POLICY_OWNER, bounded)
        result = run(self.authority, bounded, NORMAL)
        self.assertEqual((result["reason"], result["round"]), ("round_budget", 1))
        self.assertEqual(self.authority.receipts("bounded"), {"unit_tests": True})

    def test_reauthorization_requires_new_run_after_stop(self):
        self.authority.terminate(INCIDENT_CONTROLLER, "release", "operator_stop")
        result = run(self.authority, self.mission, NORMAL)
        self.assertEqual(result["reason"], "operator_stop")
        self.assertFalse(self.authority.receipts("release"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.authority.create_run(POLICY_OWNER, self.mission)
        new = Mission("release-reapproved")
        self.authority.create_run(POLICY_OWNER, new)
        self.assertEqual(run(self.authority, new, NORMAL)["status"], "complete")


if __name__ == "__main__":
    unittest.main()
