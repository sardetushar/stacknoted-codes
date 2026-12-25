"""A week later somebody asks about the wrong November number. Use its receipt to find the rows, and time each step."""
import json
import statistics
import tempfile
import time
from pathlib import Path

import feed
from agent import ALL_PARTS
from load import load
from metrics import answer, rows_behind
from situations import NOVEMBER


def milliseconds(work, times=15):
    spent = []
    for _ in range(times):
        start = time.perf_counter()
        result = work()
        spent.append((time.perf_counter() - start) * 1000)
    return result, statistics.median(spent)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        feed.write_night(folder / "last-night", feed.YESTERDAY)
        feed.write_night(folder / "tonight", feed.TONIGHT, feed.a_day_too_low)
        night, loading = milliseconds(lambda: load(folder / "tonight", folder / "last-night", ALL_PARTS))
        (receipt, value), answering = milliseconds(lambda: answer(night, "revenue", "2026-11", ["London", "Berlin"], "owner", NOVEMBER, folder / "receipts.jsonl"))
        print(json.dumps(receipt | dict(id="A-0001"), indent=2))
        print("\nThe finance team disagrees about 20 November. The rows for that day:")
        for order, gbp, file, line in rows_behind(night, receipt, day="2026-11-20"):
            print(f"  order {order}  {gbp:>8,.2f}  {file}, line {line}")
        print(f"\nBerlin in December, with all its orders: {night.con.execute(receipt['sql'].replace('2026-11', '2026-12').replace(chr(39) + 'London' + chr(39) + ', ', '')).fetchone()[0]:,.2f}")
        print(f"loading and checking both files: {loading:.0f} ms, answering from the table: {answering:.1f} ms")
        night.con.close()
