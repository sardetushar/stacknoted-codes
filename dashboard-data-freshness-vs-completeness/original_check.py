check = """
WITH received AS (
    SELECT unit, COUNT(*) AS copies,
           MIN(through_time) AS covered,
           MIN(declared_rows) AS promised
    FROM receipt
    WHERE batch = :batch
    GROUP BY unit
),
loaded AS (
    SELECT unit, COUNT(*) AS actual
    FROM claim
    WHERE batch = :batch
    GROUP BY unit
)
SELECT e.unit,
       CASE
         WHEN r.copies IS NULL THEN 'missing'
         WHEN r.copies > 1 THEN 'duplicate'
         WHEN r.covered < :cutoff THEN 'stale'
         WHEN r.promised <> COALESCE(l.actual, 0)
           THEN 'count mismatch'
         ELSE 'ready'
       END AS status
FROM expected AS e
LEFT JOIN received AS r ON r.unit = e.unit
LEFT JOIN loaded AS l ON l.unit = e.unit
ORDER BY e.unit
"""

import sqlite3

db = sqlite3.connect(":memory:")
db.executescript("""
    CREATE TABLE expected(unit TEXT PRIMARY KEY);
    INSERT INTO expected VALUES ('A'), ('B');
    CREATE TABLE receipt(
        unit TEXT NOT NULL, batch TEXT NOT NULL,
        arrived TEXT NOT NULL, through_time TEXT NOT NULL,
        declared_rows INTEGER NOT NULL
    );
    CREATE TABLE claim(
        unit TEXT NOT NULL, batch TEXT NOT NULL,
        claim_id INTEGER NOT NULL,
        PRIMARY KEY (unit, batch, claim_id)
    );
""")

run = "2026-12-15-AM"
params = {"batch": run, "cutoff": "09:00"}
a = ("A", run, "09:55", "09:00", 100)
b = ("B", run, "09:54", "09:00", 100)
empty = ("B", run, "09:54", "09:00", 0)
old = ("B", run, "09:54", "08:30", 100)
prior = ("B", "2026-12-14-AM", "09:54", "09:00", 100)

def replay(receipts, b_rows):
    db.execute("DELETE FROM receipt")
    db.execute("DELETE FROM claim")
    db.executemany("INSERT INTO receipt VALUES (?,?,?,?,?)",
                   [a, *receipts])
    for unit, size in [("A", 100), ("B", b_rows)]:
        db.executemany("INSERT INTO claim VALUES (?,?,?)",
                       [(unit, run, i) for i in range(size)])
    latest = db.execute(
        "SELECT MAX(arrived) FROM receipt WHERE batch = ?",
        (run,)).fetchone()[0]
    return latest, dict(db.execute(check, params))

for receipts, rows, expected in [
    ([b], 100, "ready"),
    ([], 0, "missing"),
    ([empty], 0, "ready"),
    ([b, b], 100, "duplicate"),
    ([old], 100, "stale"),
    ([prior], 0, "missing"),
    ([b], 99, "count mismatch"),
]:
    latest, result = replay(receipts, rows)
    print(latest, result)
    assert latest == "09:55"
    assert result == {"A": "ready", "B": expected}

db.close()
