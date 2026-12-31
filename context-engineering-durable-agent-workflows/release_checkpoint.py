from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def resume(db_path, proposed_revision):
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        revision, approved = db.execute(
            "SELECT revision, approved_revision FROM checkpoint WHERE id=1"
        ).fetchone()
        if proposed_revision != revision or approved != revision:
            return "hold"
        # Both this simulated action and its receipt live in one database.
        db.execute(
            "INSERT INTO releases(revision) VALUES (?) "
            "ON CONFLICT(revision) DO NOTHING",
            (revision,),
        )
        return db.execute(
            "SELECT id FROM releases WHERE revision=?", (revision,)
        ).fetchone()[0]


with TemporaryDirectory() as temp:
    path = Path(temp) / "workflow.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE checkpoint (
                id INTEGER PRIMARY KEY, revision TEXT, approved_revision TEXT
            );
            CREATE TABLE releases (
                id INTEGER PRIMARY KEY, revision TEXT UNIQUE
            );
            INSERT INTO checkpoint VALUES (1, 'revision-b', 'revision-a');
        """)
    print("stale summary:", resume(path, "revision-a"))
    print("new revision without approval:", resume(path, "revision-b"))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE checkpoint SET approved_revision='revision-b' WHERE id=1")
    print("first receipt:", resume(path, "revision-b"))
    print("retry receipt:", resume(path, "revision-b"))
