"""Offline release-evidence gate for the public LiteLLM advisories up to December 28, 2026."""
import json
import re
import sys
from pathlib import Path

# 1.108.33 fixes the December 18 batch but not GHSA-w5h5-479w-p5hx, so that line starts at 34.
FLOORS = {108: 34, 112: 9, 113: 7, 114: 1, 115: 0, 116: 0}
VERSION = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
CHECKS = ("health", "authorization", "routing", "spend_accounting")


def patch_status(version):
    """Scope: canonical public stable package versions, not image tags."""
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        return "manual_review"
    major, minor, patch = map(int, version.split("."))
    if major != 1 or minor > 116:
        return "manual_review" if major >= 1 else "affected"
    floor = FLOORS.get(minor)
    if floor is None or patch < floor:
        return "affected"
    return "meets_batch_floor"


def valid_digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def replica_reasons(row, approved):
    reasons = []
    status = patch_status(row.get("installed_version"))
    if status != "meets_batch_floor":
        reasons.append(status)
    if row.get("installed_version") != approved.get("version"):
        reasons.append("version_mismatch")
    if (not valid_digest(row.get("image_digest"))
            or row.get("image_digest") != approved.get("image_digest")):
        reasons.append("digest_mismatch")
    if row.get("parse_request_body_like_route") is not True:
        reasons.append("parser_protection_unconfirmed")
    checks = row.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    for name in CHECKS:
        if checks.get(name) is not True:
            reasons.append(f"check_{name}_unconfirmed")
    return reasons


def evaluate(manifest):
    """Evaluate a trusted, fresh inventory export plus independent review evidence."""
    if not isinstance(manifest, dict):
        return {"gate": ["invalid_manifest"]}
    issues = {}
    approved = manifest.get("approved")
    if not isinstance(approved, dict):
        approved = {}
    gate = []
    if (patch_status(approved.get("version")) != "meets_batch_floor"
            or not valid_digest(approved.get("image_digest"))
            or approved.get("provenance_verified") is not True):
        gate.append("approved_artifact_unconfirmed")
    if manifest.get("credential_review_complete") is not True:
        gate.append("credential_review_unconfirmed")
    if manifest.get("required_rotation_complete") is not True:
        gate.append("required_rotation_unconfirmed")

    expected = manifest.get("expected_ids")
    rows = manifest.get("replicas")
    if (not isinstance(expected, list) or not expected
            or any(not isinstance(x, str) or not x or x == "gate" for x in expected)
            or len(set(expected)) != len(expected)
            or not isinstance(rows, list)):
        gate.append("invalid_inventory")
        return {"gate": gate}

    actual_ids = []
    for row in rows:
        if not isinstance(row, dict):
            gate.append("invalid_replica")
            continue
        name = row.get("id")
        if not isinstance(name, str) or not name or name == "gate":
            gate.append("invalid_replica")
            continue
        actual_ids.append(name)
        reasons = replica_reasons(row, approved)
        if reasons:
            issues[name] = reasons
    if len(set(actual_ids)) != len(actual_ids):
        gate.append("duplicate_replica")
    if set(actual_ids) != set(expected):
        gate.append("inventory_mismatch")
    if gate:
        issues["gate"] = gate
    return issues


def main():
    if len(sys.argv) != 2:
        print("Usage: python rollout_gate.py manifest.json")
        return 2
    try:
        manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("HOLD: inventory unreadable")
        return 2
    issues = evaluate(manifest)
    if issues:
        print("HOLD")
        for name, reasons in sorted(issues.items()):
            print(f"{name}: {', '.join(reasons)}")
        return 1
    print("PASS_FOR_THIS_GATE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
