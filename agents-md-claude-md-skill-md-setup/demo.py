import tempfile
from pathlib import Path

from whatloads import report

TEAM = "# Shop\n\nRun `npm test` before you finish. Ask before changing `db/schema.sql`.\n"
LAYOUTS = {
    "AGENTS.md only": {"AGENTS.md": TEAM},
    "CLAUDE.md only": {"CLAUDE.md": TEAM},
    "both, written separately": {"AGENTS.md": TEAM, "CLAUDE.md": "Run `npm run test:all` before you finish.\n"},
    "CLAUDE.md imports AGENTS.md": {"AGENTS.md": TEAM, "CLAUDE.md": "@AGENTS.md\n"},
    "one person adds CLAUDE.local.md": {"AGENTS.md": TEAM, "CLAUDE.local.md": "My sandbox is on port 4100.\n"},
    "AGENTS.override.md added": {"AGENTS.md": TEAM, "AGENTS.override.md": "Release week: change nothing in `db/schema.sql`.\n"},
    "renamed file": {"AGENTS.md": TEAM + "See `docs/testing.md`.\n"},
}


def build(files):
    folder = tempfile.TemporaryDirectory()
    for name, text in {"db/schema.sql": "-- invented\n", **files}.items():
        path = Path(folder.name) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8", newline="\n")
    return folder


if __name__ == "__main__":
    for name, files in LAYOUTS.items():
        with build(files) as folder:
            first, second, notes = report(folder)
        print(f"{name}\n  Codex:       {first}\n  Claude Code: {second}")
        for note in notes:
            print(f"  ! {note}")
