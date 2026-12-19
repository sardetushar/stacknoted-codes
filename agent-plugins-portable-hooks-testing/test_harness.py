import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator, ValidationError

from harness import HOOKS, HOOKS_SCHEMA, invoke, post_event, pre_event, validate_event, validate_package


class HookTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cwd = Path(self.temp.name).resolve()
        self.marker = self.cwd / "review-marker.txt"
        self.marker.write_text("fixture", encoding="utf-8")

    def test_package(self):
        validate_package()

    def test_native_names(self):
        for name in ("EditFile", "ApplyChange"):
            self.assertEqual(invoke(pre_event(self.cwd, name))["decision"], "deny")
            self.assertEqual(self.marker.read_text(encoding="utf-8"), "fixture")

    def test_edit_no_opinion(self):
        self.assertIsNone(invoke(pre_event(self.cwd, kind="edit")))

    def test_missing_profile(self):
        event = pre_event(self.cwd)
        del event["tool_profile"]
        self.assertIsNone(invoke(event))

    def test_future_profile(self):
        event = pre_event(self.cwd)
        event["tool_profile"] = {"name": "future.profile", "input": {"unknown": True}}
        # Current producer schema cannot emit this. Handler robustness is tested separately.
        self.assertIsNone(invoke(event, validate_input=False))

    def test_failed_test(self):
        self.assertIn("Test command failed", invoke(post_event(self.cwd))["additional_context"])

    def test_passed_test(self):
        self.assertIsNone(invoke(post_event(self.cwd, 0)))

    def test_bad_json(self):
        with self.assertRaisesRegex(RuntimeError, "Hook failed"):
            invoke(pre_event(self.cwd), raw_input="{broken")

    def test_schema_mismatch(self):
        config = copy.deepcopy(HOOKS)
        config["$schema"] = config["$schema"].replace("1.1.0", "1.0.0")
        with self.assertRaises(ValidationError):
            Draft202012Validator(HOOKS_SCHEMA).validate(config)

    def test_empty_output_object(self):
        with self.assertRaises(ValidationError):
            validate_event("PreToolUse", "Output", {})

    def test_invalid_handler(self):
        config = copy.deepcopy(HOOKS)
        config["hooks"]["PreToolUse"].append({"args": ["bad.py"]})
        with self.assertRaises(ValidationError):
            Draft202012Validator(HOOKS_SCHEMA).validate(config)


if __name__ == "__main__":
    unittest.main()
