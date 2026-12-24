"""Approvals that cover one exact action, once. Standard library only."""
import hashlib
import json
import secrets
import sqlite3
import time

POLICY = "2026-12-24.1"


def level(tool, args):
    """Decide who may allow this action. Unknown tools and environments are refused."""
    if tool == "get_replicas":
        return "allow"
    if tool == "set_replicas" and 1 <= args.get("replicas", 0) <= 10:
        return {"staging": "allow", "production": "ask"}.get(args.get("environment"), "deny")
    return "deny"


def fingerprint(tool, args, seen):
    """The action, the state the reviewer saw and the policy, as one value."""
    text = json.dumps([tool, args, seen, POLICY], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


class Approvals:
    def __init__(self, path=":memory:", clock=time.time):
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=10)
        self.clock = clock
        self.db.execute("CREATE TABLE IF NOT EXISTS approval (id TEXT PRIMARY KEY, action TEXT, approver TEXT, expires REAL, used REAL)")

    def grant(self, tool, args, seen, requester, approver, minutes=15):
        if approver == requester:
            raise PermissionError("requester cannot approve their own action")
        key = secrets.token_urlsafe(16)
        self.db.execute("INSERT INTO approval VALUES (?,?,?,?,NULL)", (key, fingerprint(tool, args, seen), approver, self.clock() + minutes * 60))
        return key

    def use(self, key, tool, args, seen):
        """Spend the approval. The UPDATE is atomic, so only one caller can win."""
        now, action = self.clock(), fingerprint(tool, args, seen)
        won = self.db.execute("UPDATE approval SET used=? WHERE id=? AND action=? AND used IS NULL AND expires>?", (now, key, action, now)).rowcount
        if won:
            return "ok"
        row = self.db.execute("SELECT action, expires, used FROM approval WHERE id=?", (key,)).fetchone()
        if row is None:
            return "no approval"
        if row[2] is not None:
            return "already used"
        return "expired" if row[1] <= now else "action or state changed"
