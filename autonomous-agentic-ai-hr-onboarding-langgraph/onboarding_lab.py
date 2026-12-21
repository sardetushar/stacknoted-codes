"""Synthetic enterprise onboarding: constrained agent planning and durable execution."""
import json
import sqlite3
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, ValidationError

from semantic_layer import DEFAULT_CATALOG, SemanticError

POLICY_VERSION = DEFAULT_CATALOG.policy_version
ROLE_ACTIONS = {role: DEFAULT_CATALOG.actions_for(role) for role in DEFAULT_CATALOG.profiles()}
BASE_ACTIONS = ROLE_ACTIONS["engineering"]
APPROVERS = {"mgr-fixture": "manager", "sec-fixture": "security"}


class Hold(Exception):
    """A controlled workflow stop requiring investigation."""


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    actions: list[str]


class State(TypedDict, total=False):
    tenant: str
    hire_id: str
    snapshot: dict
    actions: list[str]
    plan_hash: str
    approval_roles: list[str]
    index: int
    receipts: list[str]
    status: str
    reason: str


def digest(value):
    serialized = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return sha256(serialized).hexdigest()


def validate_plan(snapshot, actions, catalog=DEFAULT_CATALOG):
    """Use the approved semantic contract to validate action set and dependencies."""
    if snapshot.get("semantic_fingerprint") != catalog.fingerprint:
        raise Hold("semantic_contract_changed")
    role = snapshot["profile"]
    if role not in catalog.profiles() or snapshot["policy_version"] != catalog.policy_version:
        raise Hold("unknown_policy_or_profile")
    required = catalog.actions_for(role)
    if len(actions) != len(required) or set(actions) != set(required):
        raise Hold("plan_outside_role_policy")
    done = set()
    for action in actions:
        if not catalog.predecessors(role, action) <= done:
            raise Hold("invalid_dependency_order")
        done.add(action)


def plan_hash(snapshot, actions):
    return digest({"snapshot": snapshot, "actions": actions})


def required_roles(snapshot, catalog=DEFAULT_CATALOG):
    return set(catalog.required_approvers(snapshot["profile"]))


class ScriptedModel(FakeMessagesListChatModel):
    """Fixture replies exercise the real tool loop without a provider call."""
    def bind_tools(self, tools, **kwargs):
        return self


def propose_plan(snapshot, proposal=None, catalog=DEFAULT_CATALOG):
    profile = snapshot["profile"]

    @tool
    def lookup_profile(role: str) -> str:
        """Read the onboarding policy for this authorized role profile."""
        if role != profile:
            return '{"error":"profile_mismatch"}'
        return json.dumps(catalog.describe_role(role))

    # A real model could choose a valid order. The fake provides repeatable scenarios.
    if proposal is None:
        proposal = list(catalog.actions_for(profile))
    model = ScriptedModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "lookup_profile",
                  "args": {"role": profile}, "id": "policy-read", "type": "tool_call"}]),
        AIMessage(content=json.dumps({"actions": proposal})),
    ])
    agent = create_agent(model=model, tools=[lookup_profile])
    with tracing_context(enabled=False):
        answer = agent.invoke({"messages": [HumanMessage(
            content=f"Read the role policy and propose onboarding actions for {profile}. "
                    "Return a JSON object containing the ordered actions."
        )]}, config={"recursion_limit": 8})["messages"][-1].content
    try:
        return Plan.model_validate_json(answer).actions
    except (ValidationError, TypeError):
        raise Hold("invalid_plan_schema") from None


class Store:
    """Local transactional fixture for the authoritative HRIS, approval and tool APIs."""
    def __init__(self, path, catalog=DEFAULT_CATALOG):
        self.path = path
        self.catalog = catalog
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS hires (
                    tenant TEXT, hire_id TEXT, subject TEXT, profile TEXT,
                    revision INTEGER, status TEXT, source_system TEXT NOT NULL DEFAULT 'canonical',
                    PRIMARY KEY (tenant, hire_id)
                );
                CREATE TABLE IF NOT EXISTS policy (id INTEGER PRIMARY KEY CHECK (id=1), version TEXT);
                CREATE TABLE IF NOT EXISTS approvals (
                    tenant TEXT, hire_id TEXT, plan_hash TEXT, role TEXT,
                    actor TEXT, decision TEXT, PRIMARY KEY (tenant, hire_id, plan_hash, role)
                );
                CREATE TABLE IF NOT EXISTS receipts (
                    tenant TEXT, hire_id TEXT, action TEXT, signature TEXT, receipt TEXT,
                    PRIMARY KEY (tenant, hire_id, action)
                );
                CREATE TABLE IF NOT EXISTS audit (
                    sequence INTEGER PRIMARY KEY, tenant TEXT, hire_id TEXT,
                    event TEXT, detail TEXT
                );
            """)
            # Preserve old synthetic fixture rows, which used canonical codes.
            columns = {r["name"] for r in conn.execute("PRAGMA table_info(hires)")}
            if "source_system" not in columns:
                conn.execute("ALTER TABLE hires ADD COLUMN source_system TEXT NOT NULL DEFAULT 'canonical'")
            conn.execute("INSERT OR IGNORE INTO policy VALUES (1,?)", (catalog.policy_version,))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as conn, conn:
            conn.row_factory = sqlite3.Row
            yield conn

    def seed(self, hire_id, profile="engineering", tenant="demo",
             source_system="canonical", status="approved"):
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO hires(tenant,hire_id,subject,profile,revision,status,source_system) "
                "VALUES (?,?,?,?,?,?,?)",
                (tenant, hire_id, f"subject-{hire_id}", profile, 1, status, source_system),
            )

    def revise(self, hire_id, status="cancelled", tenant="demo"):
        with self.connect() as conn:
            conn.execute("UPDATE hires SET revision=revision+1,status=? WHERE tenant=? AND hire_id=?",
                         (status, tenant, hire_id))

    def snapshot(self, tenant, hire_id, conn=None):
        if conn is None:
            with self.connect() as db:
                return self.snapshot(tenant, hire_id, db)
        row = conn.execute("SELECT * FROM hires WHERE tenant=? AND hire_id=?",
                           (tenant, hire_id)).fetchone()
        if row is None:
            raise Hold("hire_not_found")
        try:
            value = self.catalog.normalize_hire(dict(row))
        except SemanticError as exc:
            raise Hold(str(exc)) from None
        value["policy_version"] = conn.execute("SELECT version FROM policy WHERE id=1").fetchone()[0]
        if value["status"] != "approved":
            raise Hold("hire_not_approved")
        if value["policy_version"] != self.catalog.policy_version:
            raise Hold("unknown_policy_or_profile")
        return value

    def audit(self, conn, state, event, detail):
        conn.execute("INSERT INTO audit(tenant,hire_id,event,detail) VALUES(?,?,?,?)",
                     (state["tenant"], state["hire_id"], event, detail))

    def note(self, state, event, detail):
        with self.connect() as conn:
            self.audit(conn, state, event, detail)

    def require_current(self, conn, state):
        current = self.snapshot(state["tenant"], state["hire_id"], conn)
        if current["semantic_fingerprint"] != state["snapshot"].get("semantic_fingerprint"):
            raise Hold("semantic_contract_changed")
        if current != state["snapshot"]:
            raise Hold("source_revision_changed")
        validate_plan(current, state["actions"], self.catalog)
        if plan_hash(current, state["actions"]) != state["plan_hash"]:
            raise Hold("plan_hash_mismatch")

    def approval_status(self, conn, state):
        needed = required_roles(state["snapshot"], self.catalog)
        rows = conn.execute(
            "SELECT role,decision FROM approvals WHERE tenant=? AND hire_id=? AND plan_hash=?",
            (state["tenant"], state["hire_id"], state["plan_hash"]),
        ).fetchall()
        decisions = {row["role"]: row["decision"] for row in rows}
        if "deny" in decisions.values():
            return "denied"
        return "approved" if all(decisions.get(role) == "approve" for role in needed) else "pending"

    def review(self, state, actor, decision):
        # In a real service, actor and tenant come from authenticated identity.
        role = APPROVERS.get(actor)
        if (state["tenant"] != "demo" or role is None
                or decision not in ("approve", "deny")):
            raise PermissionError("Review authority denied")
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self.require_current(conn, state)
            if role not in required_roles(state["snapshot"], self.catalog):
                raise PermissionError("Review authority denied")
            key = (state["tenant"], state["hire_id"], state["plan_hash"], role)
            old = conn.execute(
                "SELECT actor,decision FROM approvals WHERE tenant=? AND hire_id=? AND plan_hash=? AND role=?",
                key,
            ).fetchone()
            if old:
                if tuple(old) != (actor, decision):
                    raise PermissionError("Conflicting immutable decision")
                return
            conn.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?)", (*key, actor, decision))
            self.audit(conn, state, "review", f"{role}:{decision}")

    def execute(self, state, action):
        """Atomically simulate one target API effect and its idempotent receipt."""
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self.require_current(conn, state)
            if self.approval_status(conn, state) != "approved":
                raise Hold("approval_missing_or_denied")
            if action not in state["actions"]:
                raise Hold("action_outside_plan")
            key = (state["tenant"], state["hire_id"], action)
            signature = digest({"plan_hash": state["plan_hash"], "action": action})
            existing = {r["action"]: r for r in conn.execute(
                "SELECT action,signature,receipt FROM receipts WHERE tenant=? AND hire_id=?", key[:2]
            )}
            for previous_action, row in existing.items():
                if row["signature"] != digest({"plan_hash": state["plan_hash"], "action": previous_action}):
                    raise Hold("conflicting_prior_effect")
            if action in existing:
                self.audit(conn, state, "replay", action)
                return existing[action]["receipt"], False
            prior = set(existing)
            needed = self.catalog.predecessors(state["snapshot"]["profile"], action)
            if not needed <= prior:
                raise Hold("prerequisite_receipts_missing")
            receipt = "receipt-" + digest(key)[:12]
            conn.execute("INSERT INTO receipts VALUES (?,?,?,?,?)", (*key, signature, receipt))
            self.audit(conn, state, "effect_committed", action)
            return receipt, True

    def actions(self, hire_id, tenant="demo"):
        with self.connect() as conn:
            return [r["action"] for r in conn.execute(
                "SELECT action FROM receipts WHERE tenant=? AND hire_id=? ORDER BY rowid",
                (tenant, hire_id),
            )]

    def coverage(self, state):
        """Measure distinct matching receipts at the declared plan grain."""
        validate_plan(state["snapshot"], state["actions"], self.catalog)
        if plan_hash(state["snapshot"], state["actions"]) != state["plan_hash"]:
            raise Hold("plan_hash_mismatch")
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT action,signature FROM receipts WHERE tenant=? AND hire_id=?",
                (state["tenant"], state["hire_id"]),
            ).fetchall()
        required = set(state["actions"])
        completed = {r["action"] for r in rows
                     if r["action"] in required and r["signature"] ==
                     digest({"plan_hash": state["plan_hash"], "action": r["action"]})}
        definition = self.catalog.metric_definition()
        return {"metric": definition["metric"], "grain": definition["grain"],
                "numerator": len(completed), "denominator": len(required),
                "ratio": len(completed) / len(required)}

    def events(self, hire_id, tenant="demo"):
        with self.connect() as conn:
            return [tuple(r) for r in conn.execute(
                "SELECT event,detail FROM audit WHERE tenant=? AND hire_id=? ORDER BY sequence",
                (tenant, hire_id),
            )]



def build_graph(store, checkpointer, proposal=None, crash_after=None):
    def plan_node(state):
        try:
            snapshot = store.snapshot(state["tenant"], state["hire_id"])
            actions = propose_plan(snapshot, proposal, store.catalog)
            validate_plan(snapshot, actions, store.catalog)
            approvers = sorted(required_roles(snapshot, store.catalog))
            status = "awaiting_approval" if approvers else "executing"
            result = {"snapshot": snapshot, "actions": actions,
                      "plan_hash": plan_hash(snapshot, actions), "approval_roles": approvers,
                      "index": 0, "receipts": [], "status": status}
            store.note(state, "plan_validated", result["plan_hash"])
            return result
        except Hold as exc:
            store.note(state, "hold", str(exc))
            return {"status": "manual_review", "reason": str(exc)}

    def approval_node(state):
        # No effects before interrupt. The resume payload is not authorization.
        interrupt({"hire_id": state["hire_id"], "plan_hash": state["plan_hash"],
                   "semantic_version": state["snapshot"].get("semantic_version"),
                   "policy_version": state["snapshot"]["policy_version"],
                   "actions": state["actions"], "required_roles": state.get("approval_roles", [])})
        try:
            with store.connect() as conn:
                store.require_current(conn, state)
                decision = store.approval_status(conn, state)
            if decision == "denied":
                store.note(state, "hold", "approval_denied")
                return {"status": "denied", "reason": "approval_denied"}
            return {"status": "executing" if decision == "approved" else "awaiting_approval"}
        except Hold as exc:
            store.note(state, "hold", str(exc))
            return {"status": "manual_review", "reason": str(exc)}

    def execute_node(state):
        index = state["index"]
        action = state["actions"][index]
        try:
            receipt, created = store.execute(state, action)
        except Hold as exc:
            store.note(state, "hold", str(exc))
            return {"status": "manual_review", "reason": str(exc)}
        if created and action == crash_after:
            # Effect committed, but node has not returned the next checkpoint.
            raise RuntimeError("simulated crash after committed effect")
        index += 1
        return {"index": index, "receipts": [*state["receipts"], receipt],
                "status": "complete" if index == len(state["actions"]) else "executing"}

    routes = {"awaiting_approval": "approval", "executing": "execute",
              "manual_review": END, "denied": END, "complete": END}
    graph = StateGraph(State)
    graph.add_node("plan", plan_node)
    graph.add_node("approval", approval_node)
    graph.add_node("execute", execute_node)
    graph.add_edge(START, "plan")
    for node in ("plan", "approval", "execute"):
        graph.add_conditional_edges(node, lambda state: state["status"], routes)
    return graph.compile(checkpointer=checkpointer)


def config(hire_id, tenant="demo"):
    return {"configurable": {"thread_id": digest({"tenant": tenant, "hire_id": hire_id})},
            "recursion_limit": 30}


def launch(graph, hire_id, tenant="demo"):
    """Check the stable lifecycle key before accepting another delivery."""
    cfg = config(hire_id, tenant)
    saved = graph.get_state(cfg)
    if saved.values:
        return saved.values
    return graph.invoke({"tenant": tenant, "hire_id": hire_id}, cfg)


def resume_review(graph, hire_id, tenant="demo"):
    return graph.invoke(Command(resume={"review_submitted": True}), config(hire_id, tenant))


def report(label, result, store, hire_id):
    print(f"{label}: {result['status']} effects={len(store.actions(hire_id))}")
    if result.get("reason"):
        print(f"  reason={result['reason']}")


def main():
    with TemporaryDirectory(prefix="hr-onboarding-") as tmp:
        store = Store(Path(tmp) / "systems.sqlite")
        db = str(Path(tmp) / "graph.sqlite")
        for name, profile in (("standard", "engineering"), ("finance", "finance"),
                              ("denied", "finance"), ("bad_plan", "engineering"),
                              ("crash", "engineering"), ("cancelled", "finance")):
            store.seed(name, profile)
        with SqliteSaver.from_conn_string(db) as saver:
            graph = build_graph(store, saver)
            report("standard", launch(graph, "standard"), store, "standard")
            report("duplicate delivery", launch(graph, "standard"), store, "standard")
            waiting = launch(graph, "finance")
            report("finance initial", waiting, store, "finance")
            print("  receipt coverage:", store.coverage(waiting)["ratio"])
            store.review(waiting, "mgr-fixture", "approve")
            waiting = resume_review(graph, "finance")
            report("finance manager only", waiting, store, "finance")
            store.review(waiting, "sec-fixture", "approve")
            completed = resume_review(graph, "finance")
            report("finance approved", completed, store, "finance")
            print("  receipt coverage:", store.coverage(completed)["ratio"])
            for source, raw_role, raw_status, name in (
                ("hris_a", "FIN-OPS", "READY", "mapped-a"),
                ("hris_b", "Finance Operations", "ONBOARD_APPROVED", "mapped-b"),
                ("hris_a", "FIN-UNKNOWN", "READY", "unknown-mapping"),
            ):
                store.seed(name, profile=raw_role, source_system=source, status=raw_status)
                mapped = launch(graph, name)
                report(source + " " + raw_role, mapped, store, name)
                if mapped.get("snapshot"):
                    print("  canonical role:", mapped["snapshot"]["profile"],
                          "actions:", len(mapped["actions"]), "approvers:", mapped["approval_roles"])
            denied = launch(graph, "denied")
            store.review(denied, "sec-fixture", "deny")
            report("denied", resume_review(graph, "denied"), store, "denied")
            bad = build_graph(store, saver, proposal=[*BASE_ACTIONS, "grant_admin"])
            report("out-of-policy proposal", launch(bad, "bad_plan"), store, "bad_plan")
            paused = launch(graph, "cancelled")
            store.review(paused, "mgr-fixture", "approve")
            store.review(paused, "sec-fixture", "approve")
            store.revise("cancelled")
            report("cancelled after approval", resume_review(graph, "cancelled"), store, "cancelled")
            failing = build_graph(store, saver, crash_after="create_identity")
            try:
                launch(failing, "crash")
            except RuntimeError as exc:
                if str(exc) != "simulated crash after committed effect":
                    raise
                print(f"crash: interrupted effects={len(store.actions('crash'))}")
        # Reopen both the checkpoint connection and ledger after the simulated crash.
        store = Store(Path(tmp) / "systems.sqlite")
        with SqliteSaver.from_conn_string(db) as saver:
            graph = build_graph(store, saver)
            report("recovered", graph.invoke(None, config("crash")), store, "crash")
            events = store.events("crash")
            print("identity commits:", events.count(("effect_committed", "create_identity")),
                  "identity replays:", events.count(("replay", "create_identity")))


if __name__ == "__main__":
    main()
