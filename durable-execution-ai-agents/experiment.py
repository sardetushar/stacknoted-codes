"""Kill a worker, start another, and count the payments."""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bank import DAY, Bank

HERE = Path(__file__).parent
STRATEGIES = ["no key", "new key each try", "saved key", "look first, then saved key"]
CASES = {"killed before paying": ("before", 60), "killed after paying": ("after", 60), "killed after paying, resumed 2 days later": ("after", 2 * DAY)}


def worker(folder, strategy, crash, clock):
    return subprocess.run([sys.executable, str(HERE / "worker.py"), folder, strategy, crash, str(clock)], capture_output=True, text=True, timeout=60)


def trial(strategy, crash, wait):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        first = worker(folder, strategy, crash, 1_000_000)
        second = worker(folder, strategy, "none", 1_000_000 + wait)
        assert first.returncode == 1 and second.stdout.startswith("resumed"), (first.stderr, second.stderr)
        bank = Bank(Path(folder) / "bank.db", 0)
        paid = bank.count("771")
        bank.db.close()
        return paid


def run():
    jobs = [(s, c) for s in STRATEGIES for c in CASES]
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(jobs, pool.map(lambda j: trial(j[0], *CASES[j[1]]), jobs)))


if __name__ == "__main__":
    table = run()
    print(f"{'payments made for one invoice':<30}" + "".join(f"{c:<44}" for c in CASES))
    for s in STRATEGIES:
        print(f"{s:<30}" + "".join(f"{table[s, c]:<44}" for c in CASES))
