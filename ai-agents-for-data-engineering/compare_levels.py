"""Run every fix on its own copy and show how far it gets."""
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fixes import FIXES
from gates import HERE, build, try_on_a_copy
from night import make

FILES = {"two weeks": 14, "tonight only": 1}


def stopped_by(result):
    """The first of three checks that stops a fix, or None."""
    return "dbt's own tests" if result["error"] else "the list of files" if result["outside"] else "the comparison" if result["compared"] else None


def measure(folder):
    """Each fix twice: once with a file that repeats two weeks of orders, and once with tonight's orders only."""
    warehouses = {name: make(folder / f"{days}.duckdb", days) for name, days in FILES.items()}
    before = {name: path.read_bytes() for name, path in warehouses.items()}
    with ThreadPoolExecutor(4) as pool:
        jobs = {(file, name): pool.submit(try_on_a_copy, fix, path, folder / f"copy-{FILES[file]}-{i}")
                for file, path in warehouses.items() for i, (name, fix) in enumerate(FIXES.items())}
        broken = pool.submit(try_on_a_copy, None, warehouses["two weeks"], folder / "broken").result()["error"]
        results = {file: {name: jobs[file, name].result() for name in FIXES} for file in FILES}
    assert before == {name: path.read_bytes() for name, path in warehouses.items()}
    return broken, results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        broken, results = measure(Path(folder))
    print("Before any fix:", *(line for line in broken.splitlines() if "Binder Error" in line or "sales_file" in line), sep="\n")
    for file, fixes in results.items():
        print(f"\nThe file holds {file}")
        for name, result in fixes.items():
            stop = stopped_by(result)
            print(f"  {name} ({'right' if result['right'] else 'wrong'}): {'stopped by ' + stop if stop else 'goes to a person'}")
            for line in result["outside"]:
                print("     outside its area:", line)
            for line in result["compared"]:
                print("     on the copy:", line)
    Path(sys.argv[1] if len(sys.argv) > 1 else "results.json").write_text(json.dumps(dict(broken=broken, results=results), indent=1), encoding="utf-8", newline="\n")
