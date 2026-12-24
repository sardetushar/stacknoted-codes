import unittest
from pathlib import Path

from demo import LAYOUTS, TEAM, build
from whatloads import claude, codex, report


class Loading(unittest.TestCase):
    def check(self, files, cwd="."):
        folder = build(files)
        self.addCleanup(folder.cleanup)
        return report(folder.name, Path(folder.name) / cwd)

    def test_table_in_the_guide(self):
        got = {name: self.check(files)[:2] for name, files in LAYOUTS.items()}
        self.assertEqual(got, {
            "AGENTS.md only": ("AGENTS.md", "AGENTS.md"),
            "CLAUDE.md only": ("nothing", "CLAUDE.md"),
            "both, written separately": ("AGENTS.md", "CLAUDE.md"),
            "CLAUDE.md imports AGENTS.md": ("AGENTS.md", "CLAUDE.md, AGENTS.md"),
            "one person adds CLAUDE.local.md": ("AGENTS.md", "CLAUDE.local.md"),
            "AGENTS.override.md added": ("AGENTS.override.md", "AGENTS.md"),
            "renamed file": ("AGENTS.md", "AGENTS.md")})

    def test_local_file_warning_names_the_cause(self):
        self.assertIn("Claude Code skips AGENTS.md because CLAUDE.local.md exists", self.check(LAYOUTS["one person adds CLAUDE.local.md"])[2])

    def test_conflicting_commands_and_missing_paths(self):
        self.assertTrue(any("different test commands" in n for n in self.check(LAYOUTS["both, written separately"])[2]))
        self.assertIn("AGENTS.md points to missing docs/testing.md", self.check(LAYOUTS["renamed file"])[2])
        self.assertEqual(self.check(LAYOUTS["AGENTS.md only"])[2], [])

    def test_nested_folder_order(self):
        files = {"AGENTS.md": TEAM, "api/AGENTS.md": "API rules.\n"}
        self.assertEqual(self.check(files, "api")[:2], ("AGENTS.md, api/AGENTS.md",) * 2)
        self.assertEqual(self.check(files)[:2], ("AGENTS.md",) * 2)

    def test_mention_in_code_is_not_an_import(self):
        self.assertEqual(self.check({"AGENTS.md": TEAM, "CLAUDE.md": "See `@AGENTS.md`.\n"})[1], "CLAUDE.md")

    def test_codex_stops_after_its_limit(self):
        files = {"AGENTS.md": "x" * 33000, "api/AGENTS.md": "API rules.\n"}
        first, _, notes = self.check(files, "api")
        self.assertEqual(first, "AGENTS.md")
        self.assertIn("Codex reaches its 32 KiB limit", notes)

    def test_import_loop_ends(self):
        folder = build({"CLAUDE.md": "@a.md\n", "a.md": "@CLAUDE.md\n"})
        self.addCleanup(folder.cleanup)
        self.assertEqual(len(claude(folder.name, folder.name)), 2)
        self.assertEqual(codex(folder.name, folder.name), [])


if __name__ == "__main__":
    unittest.main()
