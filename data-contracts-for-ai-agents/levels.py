"""Which part of the contract notices each change. Takes about half a minute."""
import json
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from feed import CHANGES, write
from gate import problems


def part(line):
    if "is present" in line or "is missing" in line:
        return "column list"
    if "October still" in line:
        return "agreed total"
    return "rules"


def look(change):
    with tempfile.TemporaryDirectory() as folder:
        write(change, Path(folder) / "sales.csv")
        failed = problems(Path(folder) / "sales.csv")
    # A missing column also makes the checks on that column fail. Count it once, as a missing column.
    return change, dict(failed=failed, parts=sorted({part(line) for line in failed if "missing_count" not in line or "'" in line}))


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        found = dict(pool.map(look, CHANGES))
    Path(__file__).with_name("levels.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    for change, result in found.items():
        print(f"{change:<28}{', '.join(result['parts']) or 'nothing'}")
        for line in result["failed"]:
            print(f"    {line}")
