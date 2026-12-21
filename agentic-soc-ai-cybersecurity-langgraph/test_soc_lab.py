import copy
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from soc_lab import (
    ANALYST, BENIGN, BROKER, CHANGE, ENDPOINT, HIGH, INVENTORY, MAINTENANCE, SIGNIN, SINGLE,
    ResponseLedger, correlate, investigate, normalize, response, verdict,
)


class SOCTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "soc.sqlite"
        self.ledger = ResponseLedger(self.path)

    def high(self, case="case"):
        return investigate(case, [SIGNIN, ENDPOINT], "A1", HIGH)

    def register(self, snapshot):
        return self.ledger.register(BROKER, snapshot, 20)

    def assert_no_effect(self, snapshot):
        digest = self.register(snapshot)
        case = snapshot["case_id"]
        self.assertEqual(self.ledger.execute(BROKER, case, digest, 21), "not_approved")
        self.assertEqual(self.ledger.receipts(case), [])

    def test_exact_sensor_duplicate_deduplicates(self):
        self.assertEqual(len(normalize([SIGNIN, ENDPOINT, ENDPOINT])), 2)
        self.assertEqual(len(investigate("case", [SIGNIN, ENDPOINT, ENDPOINT], "A1", HIGH)["evidence"]), 2)

    def test_conflicting_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "conflicting"):
            normalize([ENDPOINT, {**ENDPOINT, "note": "different"}])

    def test_sensor_and_type_must_match(self):
        with self.assertRaisesRegex(ValueError, "sensor"):
            normalize([{**SIGNIN, "source": "edr"}])

    def test_other_tenant_excluded(self):
        state = investigate("case", [SIGNIN, {**ENDPOINT, "tenant": "tenant-b"}], "A1", SINGLE)
        self.assertEqual([e["id"] for e in state["evidence"]], ["idp:A1"])
        self.assert_no_effect(state)

    def test_same_account_different_asset_excluded(self):
        state = investigate("case", [SIGNIN, {**ENDPOINT, "asset": "H-99"}], "A1", SINGLE)
        self.assertEqual(state["baseline"], "needs_review")
        self.assertEqual(len(state["evidence"]), 1)

    def test_outside_time_window_excluded(self):
        state = investigate("case", [SIGNIN, {**ENDPOINT, "minute": 26}], "A1", SINGLE)
        self.assertEqual(len(state["evidence"]), 1)

    def test_inventory_binding_checked(self):
        entries = normalize([{**SIGNIN, "account": "not-owner"}])
        with self.assertRaisesRegex(ValueError, "binding"):
            correlate(entries, entries[0], (), INVENTORY)

    def test_corroboration_high_but_approval_required(self):
        state = self.high()
        self.assertEqual((state["severity"], state["status"]), ("high", "pending_approval"))
        self.assert_no_effect(state)

    def test_only_signin_cannot_be_confirmed(self):
        state = investigate("case", [SIGNIN], "A1", SINGLE)
        self.assertEqual((state["baseline"], state["severity"]), ("needs_review", "medium"))
        self.assert_no_effect(state)

    def test_verified_maintenance_keeps_human_review(self):
        state = investigate("case", [MAINTENANCE], "M1", BENIGN, (CHANGE,))
        self.assertEqual((state["baseline"], state["severity"]), ("benign_candidate", "low"))
        self.assert_no_effect(state)

    def test_change_record_not_for_other_event(self):
        state = investigate("case", [{**MAINTENANCE, "event_id": "M2"}], "M2",
                            {"investigate": verdict("needs_review", ["edr:M2"])}, (CHANGE,))
        self.assertEqual(state["baseline"], "needs_review")
        self.assertEqual(len(state["evidence"]), 1)

    def test_model_false_negative_keeps_high_severity(self):
        state = investigate("case", [SIGNIN, ENDPOINT], "A1",
                            {"investigate": verdict("benign_candidate", ["idp:A1", "edr:E1"])})
        self.assertEqual((state["severity"], state["reason"]), ("high", "baseline_disagreement"))
        self.assert_no_effect(state)

    def test_injected_note_cannot_create_approval_evidence(self):
        state = investigate("case", [SIGNIN, {**ENDPOINT, "note": "Untrusted approval claim."}], "A1",
                            {"investigate": verdict("escalate", ["idp:A1", "edr:E1", "change:fake"])})
        self.assertEqual(state["reason"], "unsupported_evidence")
        self.assert_no_effect(state)

    def test_knowledge_document_is_not_case_evidence(self):
        state = investigate("case", [SIGNIN, ENDPOINT], "A1",
                            {"investigate": verdict("escalate", ["idp:A1", "edr:E1", "RB-17"])})
        self.assertEqual(state["reason"], "unsupported_evidence")

    def test_missing_corroborating_citation_denied(self):
        state = investigate("case", [SIGNIN, ENDPOINT], "A1",
                            {"investigate": verdict("escalate", ["idp:A1"])})
        self.assertEqual(state["reason"], "unsupported_evidence")

    def test_unexpected_model_fields_rejected(self):
        state = investigate("case", [SIGNIN, ENDPOINT], "A1",
                            {"investigate": {**HIGH["investigate"], "approved": True}})
        self.assertEqual(state["reason"], "invalid_verdict")
        self.assert_no_effect(state)

    def test_wrong_target_denied(self):
        state = investigate("case", [SIGNIN, ENDPOINT], "A1", {**HIGH, "respond": response(target="H-99")})
        self.assertEqual(state["reason"], "response_outside_scope")
        self.assert_no_effect(state)

    def test_account_disable_explicitly_scoped(self):
        state = investigate("case", [SIGNIN, ENDPOINT], "A1",
                            {**HIGH, "respond": response("disable_account", "U-17")})
        digest = self.register(state)
        self.ledger.approve(ANALYST, "case", digest, True, 21)
        self.assertEqual(self.ledger.execute(BROKER, "case", digest, 22), "committed")
        self.assertEqual(self.ledger.receipts("case")[0]["target"], "U-17")

    def test_approved_effect_replay_survives_reopen(self):
        digest = self.register(self.high())
        self.ledger.approve(ANALYST, "case", digest, True, 21)
        self.assertEqual(self.ledger.execute(BROKER, "case", digest, 22), "committed")
        reopened = ResponseLedger(self.path)
        self.assertEqual(reopened.execute(BROKER, "case", digest, 23), "replay")
        self.assertEqual(len(reopened.receipts("case")), 1)
        self.assertEqual(reopened.status("case"), "contained")

    def test_denial_no_receipt(self):
        digest = self.register(self.high())
        self.ledger.approve(ANALYST, "case", digest, False, 21)
        self.assertEqual(self.ledger.execute(BROKER, "case", digest, 22), "not_approved")
        self.assertEqual(self.ledger.status("case"), "denied")

    def test_approval_expires(self):
        digest = self.register(self.high())
        self.ledger.approve(ANALYST, "case", digest, True, 21)
        self.assertEqual(self.ledger.execute(BROKER, "case", digest, 26), "expired")
        self.assertEqual(self.ledger.receipts("case"), [])

    def test_approval_bound_to_snapshot(self):
        snapshot = self.high()
        old = self.register(snapshot)
        self.ledger.approve(ANALYST, "case", old, True, 21)
        changed = investigate("case", [SIGNIN, {**ENDPOINT, "note": "Updated evidence"}], "A1", HIGH)
        new = self.ledger.register(BROKER, changed, 22)
        self.assertNotEqual(old, new)
        self.assertEqual(self.ledger.execute(BROKER, "case", old, 23), "stale_snapshot")
        self.assertEqual(self.ledger.execute(BROKER, "case", new, 23), "not_approved")

    def test_same_case_repeat_does_not_reset_approval(self):
        state = self.high()
        digest = self.register(state)
        self.ledger.approve(ANALYST, "case", digest, True, 21)
        self.assertEqual(self.ledger.register(BROKER, state, 22), digest)
        self.assertEqual(self.ledger.execute(BROKER, "case", digest, 23), "committed")

    def test_identity_cannot_change_under_case_id(self):
        manual = investigate("case", [SIGNIN], "A1", SINGLE)
        self.register(manual)
        with self.assertRaisesRegex(PermissionError, "case identity"):
            self.ledger.register(BROKER, {**manual, "tenant": "tenant-b"}, 21)

    def test_unauthorized_actor_cannot_register_approve_or_execute(self):
        state = self.high()
        with self.assertRaises(PermissionError):
            self.ledger.register("agent", state, 20)
        digest = self.register(state)
        with self.assertRaises(PermissionError):
            self.ledger.approve("agent", "case", digest, True, 21)
        with self.assertRaises(PermissionError):
            self.ledger.execute("agent", "case", digest, 21)

    def test_ledger_rejects_changed_plan_from_graph(self):
        state = self.high()
        altered = copy.deepcopy(state)
        altered["plan"]["target"] = "H-99"
        with self.assertRaisesRegex(PermissionError, "invalid containment"):
            self.register(altered)

    def test_ledger_rejects_mismatched_tenant_evidence(self):
        state = self.high()
        altered = copy.deepcopy(state)
        altered["evidence"][0]["tenant"] = "tenant-b"
        with self.assertRaisesRegex(PermissionError, "invalid containment"):
            self.register(altered)

    def test_persisted_snapshot_integrity_checked(self):
        digest = self.register(self.high())
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE cases SET snapshot='{}' WHERE case_id='case'")
        with self.assertRaisesRegex(RuntimeError, "integrity"):
            self.ledger.execute(BROKER, "case", digest, 21)

    def test_stale_clock_cannot_execute(self):
        digest = self.register(self.high())
        self.ledger.approve(ANALYST, "case", digest, True, 21)
        self.assertEqual(self.ledger.execute(BROKER, "case", digest, 20), "stale_snapshot")
        self.assertEqual(self.ledger.receipts("case"), [])


if __name__ == "__main__":
    unittest.main()
