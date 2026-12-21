import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from onboarding_lab import (
    BASE_ACTIONS, ROLE_ACTIONS, Hold, Store, build_graph, config,
    launch, plan_hash, resume_review, validate_plan,
)


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.store = Store(self.path / "systems.sqlite")
        self.saver_context = SqliteSaver.from_conn_string(str(self.path / "graph.sqlite"))
        self.saver = self.saver_context.__enter__()
        self.addCleanup(self.saver_context.__exit__, None, None, None)

    def graph(self, **kwargs):
        return build_graph(self.store, self.saver, **kwargs)

    def finance(self):
        self.store.seed("f", "finance")
        graph = self.graph()
        return graph, launch(graph, "f")

    def approve(self, pending):
        self.store.review(pending, "mgr-fixture", "approve")
        self.store.review(pending, "sec-fixture", "approve")

    def test_standard_and_duplicate(self):
        self.store.seed("e")
        graph = self.graph()
        result = launch(graph, "e")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.store.actions("e"), list(BASE_ACTIONS))
        self.assertEqual(launch(graph, "e")["receipts"], result["receipts"])
        self.assertEqual(len(self.store.actions("e")), 5)

    def test_finance_requires_both_approvers(self):
        graph, waiting = self.finance()
        self.assertEqual(waiting["status"], "awaiting_approval")
        self.assertEqual(self.store.actions("f"), [])
        self.store.review(waiting, "mgr-fixture", "approve")
        waiting = resume_review(graph, "f")
        self.assertEqual(waiting["status"], "awaiting_approval")
        self.assertEqual(self.store.actions("f"), [])
        self.store.review(waiting, "sec-fixture", "approve")
        result = resume_review(graph, "f")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.store.actions("f"), list(ROLE_ACTIONS["finance"]))

    def test_resume_payload_does_not_grant_authority(self):
        graph, _ = self.finance()
        result = graph.invoke(Command(resume={"approved": True, "actor": "security"}), config("f"))
        self.assertEqual(result["status"], "awaiting_approval")
        self.assertFalse(self.store.actions("f"))

    def test_denied(self):
        graph, waiting = self.finance()
        self.store.review(waiting, "sec-fixture", "deny")
        result = resume_review(graph, "f")
        self.assertEqual(result["status"], "denied")
        self.assertFalse(self.store.actions("f"))

    def test_unauthorized_and_immutable_review(self):
        _, waiting = self.finance()
        with self.assertRaises(PermissionError):
            self.store.review(waiting, "untrusted-agent", "approve")
        self.store.review(waiting, "mgr-fixture", "approve")
        self.store.review(waiting, "mgr-fixture", "approve")
        with self.assertRaises(PermissionError):
            self.store.review(waiting, "mgr-fixture", "deny")
        self.assertEqual(self.store.events("f").count(("review", "manager:approve")), 1)

    def test_out_of_policy(self):
        self.store.seed("e")
        result = launch(self.graph(proposal=[*BASE_ACTIONS, "grant_admin"]), "e")
        self.assertEqual(result["reason"], "plan_outside_role_policy")
        self.assertFalse(self.store.actions("e"))

    def test_missing_required_action(self):
        self.store.seed("e")
        result = launch(self.graph(proposal=list(BASE_ACTIONS[:-1])), "e")
        self.assertEqual(result["reason"], "plan_outside_role_policy")
        self.assertFalse(self.store.actions("e"))

    def test_dependency_order(self):
        self.store.seed("e")
        result = launch(self.graph(proposal=[BASE_ACTIONS[1], BASE_ACTIONS[0], *BASE_ACTIONS[2:]]), "e")
        self.assertEqual(result["reason"], "invalid_dependency_order")
        self.assertFalse(self.store.actions("e"))

    def test_alternate_valid_order(self):
        self.store.seed("e")
        proposal = [BASE_ACTIONS[2], *BASE_ACTIONS[:2], *BASE_ACTIONS[3:]]
        result = launch(self.graph(proposal=proposal), "e")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.store.actions("e"), proposal)

    def test_cancelled_after_approval(self):
        graph, waiting = self.finance()
        self.approve(waiting)
        self.store.revise("f")
        result = resume_review(graph, "f")
        self.assertEqual(result["reason"], "hire_not_approved")
        self.assertFalse(self.store.actions("f"))

    def test_changed_revision_after_approval(self):
        graph, waiting = self.finance()
        self.approve(waiting)
        self.store.revise("f", status="approved")
        result = resume_review(graph, "f")
        self.assertEqual(result["reason"], "source_revision_changed")
        self.assertFalse(self.store.actions("f"))

    def test_policy_change_after_approval(self):
        graph, waiting = self.finance()
        self.approve(waiting)
        with self.store.connect() as conn:
            conn.execute("UPDATE policy SET version='onboarding-v2' WHERE id=1")
        result = resume_review(graph, "f")
        self.assertEqual(result["reason"], "unknown_policy_or_profile")
        self.assertFalse(self.store.actions("f"))

    def test_tenant_scope(self):
        self.store.seed("f", "finance", tenant="other")
        graph = self.graph()
        waiting = launch(graph, "f", tenant="other")
        with self.assertRaises(PermissionError):
            self.store.review(waiting, "mgr-fixture", "approve")
        self.assertFalse(self.store.actions("f", tenant="other"))

    def test_crash_replay(self):
        self.store.seed("e")
        with self.assertRaisesRegex(RuntimeError, "simulated crash"):
            launch(self.graph(crash_after="create_identity"), "e")
        self.assertEqual(self.store.actions("e"), ["create_identity"])
        # Open a fresh checkpoint connection and a new Store instance.
        store = Store(self.path / "systems.sqlite")
        with SqliteSaver.from_conn_string(str(self.path / "graph.sqlite")) as saver:
            result = build_graph(store, saver).invoke(None, config("e"))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(store.actions("e"), list(BASE_ACTIONS))
        self.assertEqual(store.events("e").count(("effect_committed", "create_identity")), 1)
        self.assertEqual(store.events("e").count(("replay", "create_identity")), 1)

    def test_cancel_after_partial_execution(self):
        self.store.seed("e")
        with self.assertRaisesRegex(RuntimeError, "simulated crash"):
            launch(self.graph(crash_after="create_identity"), "e")
        self.store.revise("e")
        result = self.graph().invoke(None, config("e"))
        self.assertEqual(result["status"], "manual_review")
        self.assertEqual(self.store.actions("e"), ["create_identity"])

    def test_plan_hash_tamper_and_prior_conflict(self):
        self.store.seed("e")
        result = launch(self.graph(), "e")
        tamper = dict(result, plan_hash="forged")
        with self.assertRaisesRegex(Hold, "plan_hash_mismatch"):
            self.store.execute(tamper, "create_identity")
        new_order = [BASE_ACTIONS[2], *BASE_ACTIONS[:2], *BASE_ACTIONS[3:]]
        validate_plan(result["snapshot"], new_order)
        revised = dict(result, actions=new_order,
                       plan_hash=plan_hash(result["snapshot"], new_order))
        with self.assertRaisesRegex(Hold, "conflicting_prior_effect"):
            self.store.execute(revised, "create_identity")

    def test_unknown_hire(self):
        result = launch(self.graph(), "missing")
        self.assertEqual(result["reason"], "hire_not_found")
        self.assertFalse(self.store.actions("missing"))


if __name__ == "__main__":
    unittest.main()
