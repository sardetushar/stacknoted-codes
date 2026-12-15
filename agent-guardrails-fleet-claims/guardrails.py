"""Offline example of input, tool and output checks for a fleet claims assistant."""

from contextlib import closing
from dataclasses import dataclass
import re
import sqlite3


class Denied(ValueError):
    """A stable rejection reason for callers and redacted audit records."""


@dataclass(frozen=True)
class Principal:
    tenant: str
    actor: str
    scopes: frozenset[str]


@dataclass(frozen=True)
class Evidence:
    claim: str
    state: str
    review_id: int | None = None

    def facts(self):
        return {"claim": self.claim, "state": self.state, "review_id": self.review_id}


EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
CLAIM = re.compile(r"CLM-[0-9]{3}")
TOKEN = re.compile(r"[a-zA-Z0-9_-]{1,40}")
TOOLS = {
    "read_claim": {"claim"},
    "queue_review": {"claim", "approval_ref", "request_key"},
}
SCOPES = {"read_claim": "claims:read", "queue_review": "reviews:create"}


def prepare_prompt(text, *, intent, injection_signal, safety_signal):
    """Screening signals and intent come from the host in this fixture."""
    if intent not in TOOLS:
        raise Denied("out_of_scope")
    if type(text) is not str or not text.strip() or len(text) > 600:
        raise Denied("invalid_input")
    if injection_signal != "clear" or safety_signal != "clear":
        raise Denied("input_requires_review")
    return EMAIL.sub("[email redacted]", text)


def initialize(path):
    """Use a fresh temporary database. All records are fictional."""
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE claims (
                tenant TEXT, claim TEXT, state TEXT,
                PRIMARY KEY (tenant, claim)
            );
            CREATE TABLE approvals (
                ref TEXT PRIMARY KEY, tenant TEXT, actor TEXT, claim TEXT,
                operation TEXT, request_key TEXT, expires INTEGER
            );
            CREATE TABLE reviews (
                id INTEGER PRIMARY KEY,
                tenant TEXT, actor TEXT, claim TEXT,
                approval_ref TEXT UNIQUE, request_key TEXT,
                UNIQUE (tenant, request_key)
            );
            INSERT INTO claims VALUES ('fleet-a','CLM-017','awaiting_documents');
            INSERT INTO claims VALUES ('fleet-b','CLM-071','under_review');
            INSERT INTO approvals VALUES
                ('approval-17','fleet-a','handler-a','CLM-017',
                 'queue_review','request-17',200);
        """)


def _validate(proposal, allowed):
    if type(proposal) is not dict or proposal.keys() != {"tool", "args"}:
        raise Denied("invalid_proposal")
    tool, args = proposal["tool"], proposal["args"]
    if type(tool) is not str or tool not in allowed or tool not in TOOLS:
        raise Denied("tool_not_allowed")
    if type(args) is not dict or args.keys() != TOOLS[tool]:
        raise Denied("invalid_arguments")
    if any(type(value) is not str or not TOKEN.fullmatch(value)
           for value in args.values()):
        raise Denied("invalid_arguments")
    if not CLAIM.fullmatch(args["claim"]):
        raise Denied("invalid_arguments")
    return tool, args


def invoke(path, principal, proposal, *, allowed, now):
    """Use authenticated host identity, allowed tools and time."""
    tool, args = _validate(proposal, allowed)
    if SCOPES[tool] not in principal.scopes:
        raise Denied("permission_missing")
    claim = args["claim"]
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        if tool == "queue_review":
            db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT state FROM claims WHERE tenant=? AND claim=?",
            (principal.tenant, claim),
        ).fetchone()
        if row is None:
            raise Denied("claim_unavailable")
        if tool == "read_claim":
            return Evidence(claim, row[0])
        return _queue_review(db, principal, args, now)


def _queue_review(db, principal, args, now):
    claim, ref, key = (args[k] for k in ("claim", "approval_ref", "request_key"))
    approval = db.execute(
        """SELECT tenant, actor, claim, operation, request_key, expires
           FROM approvals WHERE ref=?""",
        (ref,),
    ).fetchone()
    expected = (principal.tenant, principal.actor, claim, "queue_review", key)
    if approval is None or approval[:5] != expected:
        raise Denied("approval_mismatch")

    prior = db.execute(
        """SELECT id, actor, claim, approval_ref FROM reviews
           WHERE tenant=? AND request_key=?""",
        (principal.tenant, key),
    ).fetchone()
    if prior:
        if prior[1:] != (principal.actor, claim, ref):
            raise Denied("request_conflict")
        return Evidence(claim, "review_queued", prior[0])
    if approval[5] <= now:
        raise Denied("approval_expired")

    cursor = db.execute(
        """INSERT INTO reviews (tenant, actor, claim, approval_ref, request_key)
           VALUES (?,?,?,?,?)""",
        (principal.tenant, principal.actor, claim, ref, key),
    )
    return Evidence(claim, "review_queued", cursor.lastrowid)


def present(evidence, draft, *, safety_signal):
    """Compare structured facts and render a fixed, allowlisted response."""
    # Render from service evidence even when the proposed wording is rejected.
    accepted = (
        safety_signal == "clear"
        and type(draft) is dict
        and draft.keys() == evidence.facts().keys()
        and all(type(draft[k]) is type(v) and draft[k] == v
                for k, v in evidence.facts().items())
    )
    text = {
        "awaiting_documents": "Awaiting documents.",
        "under_review": "Claim under review.",
        "review_queued": "Handler review queued.",
    }[evidence.state]
    return f"{evidence.claim}: {text}", accepted
