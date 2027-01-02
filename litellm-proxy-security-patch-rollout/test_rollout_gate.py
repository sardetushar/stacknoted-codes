import copy
import json
import unittest
from pathlib import Path

from rollout_gate import evaluate, patch_status

BASE = json.loads(Path(__file__).with_name("ready.json").read_text())


class GateTests(unittest.TestCase):
    def setUp(self):
        self.manifest = copy.deepcopy(BASE)

    def test_affected_boundaries(self):
        for version in ("1.107.99", "1.108.32", "1.108.33", "1.109.0", "1.111.1",
                        "1.112.8", "1.113.6", "1.114.0"):
            with self.subTest(version=version):
                self.assertEqual(patch_status(version), "affected")

    def test_fixed_boundaries(self):
        for version in ("1.108.34", "1.112.9", "1.112.10", "1.113.7",
                        "1.114.1", "1.114.2", "1.115.0", "1.115.1", "1.108.36", "1.116.0"):
            with self.subTest(version=version):
                self.assertEqual(patch_status(version), "meets_batch_floor")

    def test_manual_review(self):
        for version in ("1.117.0", "2.0.0", "1.114.2rc1", "v1.112.1-enterprise.1",
                        "1.114.2+custom", None, "latest"):
            with self.subTest(version=version):
                self.assertEqual(patch_status(version), "manual_review")
                self.manifest["replicas"][0]["installed_version"] = version
                self.assertIn("manual_review", evaluate(self.manifest)["proxy-a"])

    def test_newer_approved_versions_with_matching_inventory(self):
        for version in ("1.108.36", "1.115.1", "1.116.0"):
            with self.subTest(version=version):
                self.manifest["approved"]["version"] = version
                for row in self.manifest["replicas"]:
                    row["installed_version"] = version
                self.assertEqual(evaluate(self.manifest), {})

    def test_ready(self):
        self.assertEqual(evaluate(self.manifest), {})

    def test_mixed_fleet(self):
        mixed = json.loads(Path(__file__).with_name("mixed.json").read_text())
        self.assertIn("affected", evaluate(mixed)["proxy-b"])
        self.assertIn("required_rotation_unconfirmed", evaluate(mixed)["gate"])

    def test_patched_digest_mismatch(self):
        self.manifest["replicas"][0]["image_digest"] = "sha256:" + "b" * 64
        self.assertIn("digest_mismatch", evaluate(self.manifest)["proxy-a"])

    def test_approved_artifact_not_verified(self):
        self.manifest["approved"]["provenance_verified"] = False
        self.assertIn("approved_artifact_unconfirmed", evaluate(self.manifest)["gate"])

    def test_parser_flag_false_or_missing(self):
        row = self.manifest["replicas"][0]
        row["parse_request_body_like_route"] = False
        self.assertIn("parser_protection_unconfirmed", evaluate(self.manifest)["proxy-a"])
        del row["parse_request_body_like_route"]
        self.assertIn("parser_protection_unconfirmed", evaluate(self.manifest)["proxy-a"])

    def test_missing_replica(self):
        self.manifest["replicas"].pop()
        self.assertIn("inventory_mismatch", evaluate(self.manifest)["gate"])

    def test_duplicate_replica(self):
        self.manifest["replicas"].append(self.manifest["replicas"][0])
        self.assertIn("duplicate_replica", evaluate(self.manifest)["gate"])

    def test_empty_inventory(self):
        self.manifest["expected_ids"] = []
        self.manifest["replicas"] = []
        self.assertIn("invalid_inventory", evaluate(self.manifest)["gate"])

    def test_failed_or_unknown_smoke_test(self):
        checks = self.manifest["replicas"][0]["checks"]
        checks["authorization"] = False
        del checks["spend_accounting"]
        self.assertIn("check_authorization_unconfirmed", evaluate(self.manifest)["proxy-a"])
        self.assertIn("check_spend_accounting_unconfirmed", evaluate(self.manifest)["proxy-a"])

    def test_credential_review_missing(self):
        del self.manifest["credential_review_complete"]
        self.assertIn("credential_review_unconfirmed", evaluate(self.manifest)["gate"])

    def test_old_but_individually_patched_version(self):
        self.manifest["replicas"][0]["installed_version"] = "1.113.7"
        self.assertEqual(evaluate(self.manifest)["proxy-a"], ["version_mismatch"])

    def test_non_boolean_does_not_pass(self):
        self.manifest["replicas"][0]["parse_request_body_like_route"] = 1
        self.assertIn("parser_protection_unconfirmed", evaluate(self.manifest)["proxy-a"])

    def test_bad_manifest(self):
        self.assertEqual(evaluate([]), {"gate": ["invalid_manifest"]})


if __name__ == "__main__":
    unittest.main()
