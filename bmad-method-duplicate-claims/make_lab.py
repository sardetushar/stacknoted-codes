"""Make a new exercise directory without copying the reference solution."""

import argparse
from pathlib import Path
from shutil import copyfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New directory with an existing parent")
    target = parser.parse_args().destination
    source = Path(__file__).resolve().parent
    try:
        target.mkdir()
    except FileExistsError:
        parser.error("Choose a new directory. Existing files will not be overwritten.")
    copyfile(source / "starter" / "claims.py", target / "claims.py")
    for name in ("test_claims.py", "demo.py", "BRIEF.md"):
        copyfile(source / name, target / name)
    (target / ".gitignore").write_text("__pycache__/\n*.pyc\n*.db\n", encoding="utf-8")
    print(f"Created {target.resolve()}. Run python -m unittest -v there.")


if __name__ == "__main__":
    main()
