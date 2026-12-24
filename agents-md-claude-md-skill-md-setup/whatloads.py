"""Show which instruction files Codex and Claude Code read at the start of a session.

  python whatloads.py REPOSITORY [WORKING_DIRECTORY]

This applies the default rules in each product's documentation, read on 24 December 2026.
It does not start either product. Personal and organization-wide files are left out.
"""
import re
import sys
from pathlib import Path

CODEX_LIMIT = 32 * 1024
TARGET_LINES = 200
PATH = re.compile(r"`((?:[\w.-]+/)+[\w.-]+|[\w-]+\.(?:md|json|toml|ya?ml|py|sh|ts|js))`")
TEST = re.compile(r"`((?:npm|pnpm|yarn|uv run|make|python -m|cargo|go) ?(?:run )?(?:test|pytest)[^`]*)`")


def chain(root, cwd):
    """Folders from the repository root down to the working directory."""
    root, cwd = Path(root).resolve(), Path(cwd).resolve()
    steps = [cwd, *cwd.parents]
    return list(reversed(steps[: steps.index(root) + 1]))


def filled(path):
    return path.is_file() and path.read_text("utf-8").strip()


def codex(root, cwd):
    """At most one file per folder, the override first. Stops once the total reaches 32 KiB."""
    found, size = [], 0
    for folder in chain(root, cwd):
        for name in ("AGENTS.override.md", "AGENTS.md"):
            path = folder / name
            if filled(path):
                if size >= CODEX_LIMIT:
                    return found
                found.append(path)
                size += len(path.read_bytes())
                break
    return found


def imports(path, depth=4):
    """Files pulled in with @path. Mentions inside code are only text."""
    text = re.sub(r"```.*?```|`[^`\n]*`", "", path.read_text("utf-8"), flags=re.S)
    found = []
    for ref in re.findall(r"(?:^|\s)@([\w./-]+)", text):
        target = (path.parent / ref).resolve()
        if depth and target.is_file():
            found += [target, *imports(target, depth - 1)]
    return found


def claude(root, cwd):
    """CLAUDE.md files if there are any at or above the working directory, otherwise AGENTS.md files."""
    folders = chain(root, cwd)
    own = [p for f in folders for p in (f / "CLAUDE.md", f / ".claude/CLAUDE.md", f / "CLAUDE.local.md") if p.is_file()]
    start = own or [p for f in folders for p in (f / "AGENTS.md", f / ".claude/AGENTS.md") if p.is_file()]
    found = []
    for path in start:
        for item in (path.resolve(), *imports(path)):
            if item not in found:
                found.append(item)
    return found


def warnings(root, cwd):
    root = Path(root).resolve()
    a, b, notes = codex(root, cwd), claude(root, cwd), []
    show = lambda p: Path(p).resolve().relative_to(root).as_posix()
    team = {show(p) for p in a if p.name == "AGENTS.md"}
    missed = team - {show(p) for p in b}
    if missed:
        cause = "CLAUDE.local.md" if any(p.name == "CLAUDE.local.md" for p in b) and not any(p.name == "CLAUDE.md" for p in b) else "CLAUDE.md"
        notes.append(f"Claude Code skips {', '.join(sorted(missed))} because {cause} exists")
    if b and not a:
        notes.append("Codex finds no instructions")
    if sum(len(Path(p).read_bytes()) for p in a) >= CODEX_LIMIT:
        notes.append("Codex reaches its 32 KiB limit")
    commands = {}
    for path in dict.fromkeys([*map(lambda p: Path(p).resolve(), a), *b]):
        text = path.read_text("utf-8")
        if len(text.splitlines()) > TARGET_LINES:
            notes.append(f"{show(path)} is over {TARGET_LINES} lines")
        for ref in PATH.findall(text):
            if not (path.parent / ref).exists() and not (root / ref).exists():
                notes.append(f"{show(path)} points to missing {ref}")
        for command in TEST.findall(text):
            commands.setdefault(command, show(path))
    if len(commands) > 1:
        notes.append("different test commands: " + ", ".join(f"`{c}` in {f}" for c, f in commands.items()))
    return notes


def report(root, cwd=None):
    cwd, base = cwd or root, Path(root).resolve()
    names = lambda files: ", ".join(Path(f).resolve().relative_to(base).as_posix() for f in files) or "nothing"
    return names(codex(root, cwd)), names(claude(root, cwd)), warnings(root, cwd)


if __name__ == "__main__":
    first, second, notes = report(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(f"Codex:       {first}\nClaude Code: {second}")
    print("\n".join(f"  ! {n}" for n in notes) or "  no warnings")
    sys.exit(1 if notes else 0)
