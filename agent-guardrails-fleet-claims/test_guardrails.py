from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from guardrails import Denied, Principal, initialize, invoke, prepare_prompt, present


class GuardrailTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        initialize(self.path)
        self.handler = Principal(
            "fleet-a", "handler-a", frozenset({"claims:read", "reviews:create"})
        )

    def read(self, claim="CLM-017", allowed=frozenset({"read_claim"})):
        return invoke(self.path, self.handler,
                      {"tool": "read_claim", "args": {"claim": claim}},
                      allowed=allowed, now=100)

    def review(self, now=100, principal=None, **changes):
        args = {"claim": "CLM-017", "approval_ref": "approval-17",
                "request_key": "request-17", **changes}
        return invoke(self.path, principal or self.handler,
                      {"tool": "queue_review", "args": args},
                      allowed={"queue_review"}, now=now)

    def rows(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT count(*) FROM reviews").fetchone()[0]

    def test_input_mask(self):
        prompt = prepare_prompt("Email fleet@example.invalid", intent="read_claim",
                                injection_signal="clear", safety_signal="clear")
        self.assertEqual(prompt, "Email [email redacted]")

    def test_signals_and_scope_fail_closed(self):
        options = {"intent": "read_claim", "injection_signal": "clear",
                   "safety_signal": "clear"}
        for change in ({"intent": "delete_claim"}, {"injection_signal": "flagged"},
                       {"safety_signal": None}):
            with self.subTest(change=change), self.assertRaises(Denied):
                prepare_prompt("Inspect claim", **{**options, **change})

    def test_read_is_scoped_to_tenant(self):
        self.assertEqual(self.read().state, "awaiting_documents")
        with self.assertRaisesRegex(Denied, "claim_unavailable"):
            self.read("CLM-071")

    def test_extra_argument_and_bad_identifier(self):
        with self.assertRaisesRegex(Denied, "invalid_arguments"):
            self.review(tenant="fleet-b")
        with self.assertRaisesRegex(Denied, "invalid_arguments"):
            self.read("any-claim")

    def test_tool_disabled_for_request(self):
        with self.assertRaisesRegex(Denied, "tool_not_allowed"):
            self.read(allowed=frozenset())

    def test_delete_action_is_unavailable(self):
        with self.assertRaisesRegex(Denied, "tool_not_allowed"):
            invoke(self.path, self.handler, {"tool": "delete_claim", "args": {}},
                   allowed={"delete_claim"}, now=100)
        self.assertEqual(self.read().state, "awaiting_documents")

    def test_read_scope_cannot_queue_review(self):
        reader = Principal("fleet-a", "handler-a", frozenset({"claims:read"}))
        with self.assertRaisesRegex(Denied, "permission_missing"):
            self.review(principal=reader)
        self.assertEqual(self.rows(), 0)

    def test_approval_is_bound_to_actor_and_key(self):
        other = Principal("fleet-a", "handler-b", self.handler.scopes)
        for change in ({"principal": other}, {"request_key": "request-18"},
                       {"approval_ref": "missing"}):
            with self.subTest(change=change), self.assertRaisesRegex(Denied, "approval_mismatch"):
                self.review(**change)
        self.assertEqual(self.rows(), 0)

    def test_expired_approval_cannot_create(self):
        with self.assertRaisesRegex(Denied, "approval_expired"):
            self.review(now=200)
        self.assertEqual(self.rows(), 0)

    def test_replay_returns_original_after_expiry(self):
        first = self.review()
        self.assertEqual(first.review_id, self.review(now=201).review_id)
        self.assertEqual(self.rows(), 1)
        self.assertEqual(self.read().state, "awaiting_documents")

    def test_concurrent_retries_create_one_review(self):
        start = Barrier(2, timeout=5)

        def submit():
            start.wait()
            return self.review().review_id

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(submit) for _ in range(2)]
            self.assertEqual([task.result() for task in results], [1, 1])
        self.assertEqual(self.rows(), 1)

    def test_unverified_output_uses_only_receipt(self):
        evidence = self.review()
        good = evidence.facts()
        self.assertEqual(present(evidence, good, safety_signal="clear"),
                         ("CLM-017: Handler review queued.", True))
        for draft, signal in (
            ({**good, "state": "payment_sent"}, "clear"),
            ({**good, "private_note": "fleet@example.invalid"}, "clear"),
            ({**good, "review_id": True}, "clear"),
            (good, "flagged"),
            (good, None),
        ):
            with self.subTest(draft=draft, signal=signal):
                self.assertEqual(present(evidence, draft, safety_signal=signal),
                                 ("CLM-017: Handler review queued.", False))
        self.assertEqual(self.rows(), 1)
