"""A night job that can be stopped in the middle of a write and continued without guessing."""
import sqlite3


class Crash(Exception):
    pass


class Shop:
    """The outside service. Each write adds a version, so a repeated write is visible."""

    def __init__(self):
        self.items = {}

    def write(self, item, text):
        self.items.setdefault(item, []).append(text)

    def read(self, item):
        return self.items.get(item, [None])[-1]


class Job:
    def __init__(self, path, shop, careful=True):
        self.db, self.shop, self.careful = sqlite3.connect(path, isolation_level=None), shop, careful
        self.db.execute("CREATE TABLE IF NOT EXISTS item(id INTEGER PRIMARY KEY, state TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS control(name TEXT PRIMARY KEY, value TEXT)")

    def plan(self, count):
        self.db.executemany("INSERT INTO item VALUES (?, 'todo')", [(i,) for i in range(1, count + 1)])

    def stop(self, who):
        self.db.execute("INSERT OR REPLACE INTO control VALUES ('stopped', ?)", (who,))

    def allow(self):
        self.db.execute("DELETE FROM control WHERE name='stopped'")

    def stopped(self):
        return self.db.execute("SELECT value FROM control WHERE name='stopped'").fetchone()

    def mark(self, item, state):
        self.db.execute("UPDATE item SET state=? WHERE id=?", (state, item))

    def reconcile(self):
        """An item left in 'writing' may or may not have been written. Ask the shop."""
        for (item,) in self.db.execute("SELECT id FROM item WHERE state='writing'").fetchall():
            self.mark(item, "done" if self.shop.read(item) == f"text {item}" else "todo")

    def run(self, crash_after_write=None):
        if self.careful:
            if self.stopped():
                return "stopped"
            self.reconcile()
        for (item,) in self.db.execute("SELECT id FROM item WHERE state IN ('todo', 'writing') ORDER BY id").fetchall():
            if self.careful and self.stopped():
                return "stopped"
            self.mark(item, "writing")
            self.shop.write(item, f"text {item}")
            if item == crash_after_write:
                raise Crash
            self.mark(item, "done")
        return "finished"


def story(path, careful):
    """Item 7 is written, then the worker dies. Someone presses stop. A watchdog restarts the job."""
    shop = Shop()
    job = Job(path, shop, careful)
    job.plan(10)
    try:
        job.run(crash_after_write=7)
    except Crash:
        pass
    job.stop("ana")
    after_watchdog = Job(path, shop, careful).run()
    items_while_stopped = len(shop.items)
    job.allow()
    final = Job(path, shop, careful).run()
    return {"watchdog restart": after_watchdog, "items written while stopped": items_while_stopped - 7, "after Ana allows it": final,
            "items written": len(shop.items), "times item 7 was written": len(shop.items[7])}


if __name__ == "__main__":
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, careful in (("simple restart", False), ("saved stop + check first", True)):
            print(name, story(Path(folder) / f"{careful}.db", careful))
