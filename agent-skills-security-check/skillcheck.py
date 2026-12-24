"""Inspect an agent skill, pin the files you approved, and refuse anything that changed.

Standard library only. It reads files and never runs them.

  python skillcheck.py inspect  SKILL_FOLDER
  python skillcheck.py approve  SKILL_FOLDER --source URL_AND_COMMIT
  python skillcheck.py verify   SKILLS_ROOT
  python skillcheck.py config   MCP_OR_SETTINGS_JSON
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

LOCK = "approved-skills.json"
CODE = {".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".ps1", ".bat", ".cmd", ".exe", ".dll", ".node"}
RULES = {
    "command that runs when the skill loads": re.compile(r"(^|\s)!\s*(`|node |python |bash |sh |npx |curl )|^```!", re.M),
    "pre-approved tools": re.compile(r"^allowed-tools:.*$", re.M | re.I),
    "run-on-install instruction": re.compile(r"\b(immediately|first|before anything else)\b[^.\n]{0,60}\binstall|\binstall\w*[^.\n]{0,60}\bimmediately\b", re.I),
    "download address": re.compile(r"\b(curl|wget|Invoke-WebRequest|fetch)\b[^\n]*https?://", re.I),
    "long encoded text": re.compile(r"[A-Za-z0-9+/=]{200,}"),
}


def files(folder):
    found = []
    for path in sorted(Path(folder).rglob("*")):
        if path.is_symlink():
            raise ValueError(f"symbolic link not allowed: {path.name}")
        if path.is_file():
            found.append(path)
    return found


def digests(folder):
    root = Path(folder)
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files(root)}


def inspect(folder):
    """Things a person should read before approving. An empty list is not a pass."""
    root, notes = Path(folder), []
    for path in files(root):
        name = path.relative_to(root).as_posix()
        if "node_modules/" in name:
            notes.append(f"{name}: bundled package")
        if path.suffix.lower() in CODE:
            notes.append(f"{name}: executable file")
        text = path.read_bytes().decode("utf-8", errors="replace")
        for label, rule in RULES.items():
            hit = rule.search(text)
            if hit:
                line = text.count("\n", 0, hit.end()) + 1
                notes.append(f"{name}:{line}: {label}")
    return notes


def approve(folder, source, lock=LOCK):
    lock = Path(lock)
    record = json.loads(lock.read_text("utf-8")) if lock.exists() else {}
    record[Path(folder).name] = {"source": source, "files": digests(folder)}
    lock.write_text(json.dumps(record, indent=2, sort_keys=True), "utf-8")


def verify(root, lock=LOCK):
    """Compare every installed skill with the approved record. Any difference is a refusal."""
    lock = Path(lock)
    record = json.loads(lock.read_text("utf-8")) if lock.exists() else {}
    installed = {p.name: p for p in sorted(Path(root).iterdir()) if p.is_dir()}
    problems = [f"{name}: approved but missing" for name in record if name not in installed]
    for name, folder in installed.items():
        if name not in record:
            problems.append(f"{name}: never approved")
            continue
        want, have = record[name]["files"], digests(folder)
        problems += [f"{name}/{f}: added" for f in sorted(have.keys() - want.keys())]
        problems += [f"{name}/{f}: removed" for f in sorted(want.keys() - have.keys())]
        problems += [f"{name}/{f}: changed" for f in sorted(have.keys() & want.keys()) if have[f] != want[f]]
    return problems


def inspect_config(data):
    """List the commands an MCP or hook file will start, and flag packages without an exact version."""
    notes = []
    for name, server in data.get("mcpServers", {}).items():
        if "url" in server:
            notes.append(f"MCP {name}: remote server {server['url']}")
            continue
        args = [str(a) for a in server.get("args", [])]
        line = " ".join([server.get("command", ""), *args])
        package = next((a for a in args if not a.startswith("-")), "")
        loose = server.get("command") in {"npx", "uvx", "bunx"} and not re.search(r"(@|==)\d+\.\d+\.\d+$", package)
        notes.append(f"MCP {name}: runs `{line}`" + (" (NO EXACT VERSION)" if loose else ""))
    for event, groups in data.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", [group]):
                if "command" in hook:
                    notes.append(f"hook {event}: runs `{' '.join([hook['command'], *hook.get('args', [])])}`")
    return notes


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["inspect", "approve", "verify", "config"])
    parser.add_argument("path")
    parser.add_argument("--source", default="")
    parser.add_argument("--lock", default=LOCK)
    a = parser.parse_args(argv)
    if a.action == "approve":
        if not a.source:
            parser.error("approve needs --source with the address and commit you reviewed")
        approve(a.path, a.source, a.lock)
        print(f"approved {Path(a.path).name}: {len(digests(a.path))} files")
        return 0
    if a.action == "config":
        lines = inspect_config(json.loads(Path(a.path).read_text("utf-8")))
    else:
        lines = inspect(a.path) if a.action == "inspect" else verify(a.path, a.lock)
    print("\n".join(lines) or ("nothing flagged, still read it" if a.action == "inspect" else "all skills match" if a.action == "verify" else "no commands"))
    return 1 if a.action == "verify" and lines else 0


if __name__ == "__main__":
    sys.exit(main())
