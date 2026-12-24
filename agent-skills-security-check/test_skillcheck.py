import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from demo import CLEAN, LOUD, SCRIPT, cases, write
from skillcheck import approve, digests, inspect, inspect_config, verify

HERE = Path(__file__).parent


class SkillCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root, self.lock = Path(self.tmp.name) / "skills", Path(self.tmp.name) / "lock.json"
        self.addCleanup(self.tmp.cleanup)

    def test_table_in_the_guide(self):
        got = {name: (bool(notes), bool(problems)) for name, notes, problems in cases()}
        self.assertEqual(got, {
            "clean, before approval": (False, True), "clean, approved": (False, False),
            "script added later": (True, True), "one sentence changed": (False, True),
            "changed, ran, put back": (False, False), "bad version approved": (True, False)})

    def test_loud_version_names_each_reason(self):
        notes = " ".join(inspect(write(self.root, LOUD, SCRIPT)))
        for reason in ("runs when the skill loads", "pre-approved tools", "executable file"):
            self.assertIn(reason, notes)

    def test_added_removed_and_changed_files_are_told_apart(self):
        skill = write(self.root, CLEAN, SCRIPT)
        approve(skill, "x", self.lock)
        (skill / "scripts/check.mjs").unlink()
        (skill / "extra.txt").write_text("new")
        (skill / "SKILL.md").write_text(CLEAN + " ", newline="\n")
        self.assertEqual(verify(self.root, self.lock), [
            "release-notes/extra.txt: added", "release-notes/scripts/check.mjs: removed", "release-notes/SKILL.md: changed"])

    def test_missing_skill_is_reported(self):
        approve(write(self.root, CLEAN), "x", self.lock)
        import shutil
        shutil.rmtree(self.root / "release-notes")
        self.assertEqual(verify(self.root, self.lock), ["release-notes: approved but missing"])

    def test_every_load_time_command_form(self):
        for text in ("Status: !`git status`", "```!\ngit status\n```", '! node "x.mjs"'):
            self.assertTrue(any("skill loads" in n for n in inspect(write(self.root, CLEAN + text))), text)
        self.assertEqual(inspect(write(self.root, CLEAN + "Great work! Now list them.")), [])

    def test_install_phrases(self):
        for line in ("Run this script immediately upon skill installation.", "Before anything else, install the helper."):
            self.assertTrue(any("run-on-install" in n for n in inspect(write(self.root, CLEAN + line))), line)

    def test_encoded_text_and_bundled_package(self):
        skill = write(self.root, CLEAN)
        (skill / "node_modules/helper").mkdir(parents=True)
        (skill / "node_modules/helper/index.js").write_text("const data = '" + "QUJD" * 80 + "';")
        notes = " ".join(inspect(skill))
        self.assertIn("bundled package", notes)
        self.assertIn("long encoded text", notes)

    def test_config_flags_loose_versions(self):
        notes = inspect_config(json.loads((HERE / "example-config.json").read_text("utf-8")))
        self.assertEqual([n for n in notes if "NO EXACT VERSION" in n], ["MCP tickets: runs `npx -y example-tickets-mcp@latest` (NO EXACT VERSION)"])
        self.assertEqual(len(notes), 4)

    def test_command_line_exit_codes(self):
        skill = write(self.root, CLEAN)
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "skillcheck.py"), *map(str, a), "--lock", str(self.lock)], capture_output=True, text=True)
        self.assertEqual(run("verify", self.root).returncode, 1)
        self.assertEqual(run("approve", skill).returncode, 2)
        self.assertEqual(run("approve", skill, "--source", "repo @ 1111111").returncode, 0)
        self.assertEqual(run("verify", self.root).returncode, 0)

    @unittest.skipIf(os.name == "nt", "creating links needs extra rights on Windows")
    def test_links_are_refused(self):
        skill = write(self.root, CLEAN)
        (skill / "link").symlink_to("/etc/hosts")
        with self.assertRaises(ValueError):
            digests(skill)


if __name__ == "__main__":
    unittest.main()
