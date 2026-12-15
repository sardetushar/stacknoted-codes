"""Run with python demo.py from the example folder."""

from pathlib import Path
from tempfile import TemporaryDirectory

from claims import Conflict, initialize, submit


def main():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "demo.db"
        initialize(path)
        for tenant, key, cents in [
            ("A", "r-17", 12500), ("A", "r-17", 12500),
            ("A", "r-17", 15000), ("A", "r-18", 12500),
            ("B", "r-17", 12500),
        ]:
            try:
                result = submit(path, tenant, key, "P-4", cents)
                status = "created" if result.created else "replayed"
                print(tenant, key, cents, status, result.claim_id)
            except Conflict:
                print(tenant, key, cents, "conflict")


if __name__ == "__main__":
    main()
