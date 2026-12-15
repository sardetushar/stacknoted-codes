"""A retry-safe claim intake exercise for BMad Method."""

from contextlib import closing
import sqlite3
from typing import NamedTuple


class Conflict(ValueError):
    """The same request key was used for different claim details."""


class Receipt(NamedTuple):
    claim_id: int
    created: bool


def initialize(path):
    """Create a fresh demo schema. There is no upgrade path for existing tables."""
    with closing(sqlite3.connect(path)) as db:
        db.execute("""
            CREATE TABLE claims (
                claim_id INTEGER PRIMARY KEY,
                tenant TEXT NOT NULL,
                request_key TEXT NOT NULL,
                policy TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                UNIQUE (tenant, request_key)
            )
        """)


def submit(path, tenant, key, policy, amount_cents):
    """The caller supplies a trusted tenant and reuses the key on retries."""
    for field in (tenant, key, policy):
        if not isinstance(field, str) or not field.strip():
            raise ValueError("Expected nonblank text")
    if type(amount_cents) is not int or not 0 < amount_cents < 2**63:
        raise ValueError("Expected a positive SQLite integer in cents")

    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        cursor = db.execute("""
            INSERT INTO claims (tenant, request_key, policy, amount_cents)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (tenant, request_key) DO NOTHING
        """, (tenant, key, policy, amount_cents))
        if cursor.rowcount == 1:
            return Receipt(cursor.lastrowid, True)

        # Read the winner inside the same transaction, even after a race.
        claim_id, saved_policy, saved_cents = db.execute("""
            SELECT claim_id, policy, amount_cents
            FROM claims
            WHERE tenant = ? AND request_key = ?
        """, (tenant, key)).fetchone()
        if (saved_policy, saved_cents) != (policy, amount_cents):
            raise Conflict("Request key already used for different details")
        return Receipt(claim_id, False)
