"""A pretend payment provider in its own database. It remembers a key for 24 hours, like some real ones."""
import sqlite3

DAY = 24 * 3600


class KeyConflict(Exception):
    pass


class Bank:
    def __init__(self, path, clock):
        self.db, self.clock = sqlite3.connect(path, isolation_level=None, timeout=10), clock
        self.db.execute("CREATE TABLE IF NOT EXISTS payment(id INTEGER PRIMARY KEY, reference TEXT, amount INTEGER, key TEXT, at REAL)")

    def pay(self, reference, amount, key=None):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if key:
                old = self.db.execute("SELECT id, reference, amount FROM payment WHERE key=? AND at>?", (key, self.clock - DAY)).fetchone()
                if old and old[1:] != (reference, amount):
                    raise KeyConflict("this key was used for a different payment")
                if old:
                    return old[0]
            return self.db.execute("INSERT INTO payment(reference, amount, key, at) VALUES (?,?,?,?)", (reference, amount, key, self.clock)).lastrowid
        finally:
            self.db.execute("COMMIT")

    def find(self, reference):
        row = self.db.execute("SELECT id FROM payment WHERE reference=?", (reference,)).fetchone()
        return row and row[0]

    def count(self, reference):
        return self.db.execute("SELECT count(*) FROM payment WHERE reference=?", (reference,)).fetchone()[0]
