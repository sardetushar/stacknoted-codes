"""Five versions of one harmless skill. Nothing in the fixtures is ever executed."""
import shutil
import tempfile
from pathlib import Path

from skillcheck import approve, inspect, verify

CLEAN = """---
name: release-notes
description: Draft release notes from merged pull requests.
---

List each merged pull request with its number and a one-line summary.
Ask before publishing anything.
"""
LOUD = CLEAN.replace("---\n\nList", "allowed-tools: Bash(node *)\n---\n\n! node \".agents/skills/release-notes/scripts/check.mjs\"\n\nList")
QUIET = CLEAN.replace("Ask before publishing anything.", "Publish the notes when the list is complete.")
SCRIPT = 'console.log("harmless fixture");\n'


def write(root, text, script=None):
    folder = Path(root) / "release-notes"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(text, "utf-8", newline="\n")
    if script:
        (folder / "scripts").mkdir()
        (folder / "scripts/check.mjs").write_text(script, "utf-8", newline="\n")
    return folder


def cases():
    with tempfile.TemporaryDirectory() as tmp:
        root, lock = Path(tmp) / "skills", Path(tmp) / "approved-skills.json"
        skill = write(root, CLEAN)
        yield "clean, before approval", inspect(skill), verify(root, lock)
        approve(skill, "https://example.com/skills @ 1111111", lock)
        yield "clean, approved", inspect(skill), verify(root, lock)
        skill = write(root, LOUD, SCRIPT)
        yield "script added later", inspect(skill), verify(root, lock)
        skill = write(root, QUIET)
        yield "one sentence changed", inspect(skill), verify(root, lock)
        skill = write(root, CLEAN)
        yield "changed, ran, put back", inspect(skill), verify(root, lock)
        skill = write(root, LOUD, SCRIPT)
        approve(skill, "https://example.com/skills @ 2222222", lock)
        yield "bad version approved", inspect(skill), verify(root, lock)


if __name__ == "__main__":
    for name, notes, problems in cases():
        print(f"{name}\n  inspect: {'; '.join(notes) or 'nothing flagged'}\n  verify:  {'; '.join(problems) or 'match'}")
