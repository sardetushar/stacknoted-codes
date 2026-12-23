"""A LangGraph refund worker that can lose its pod without losing its place.

Jobs, checkpoints and the refund ledger live in Postgres. The refund ledger stands in for a payment
provider. No model and no real payment service is called.
"""
import operator
import os
import signal
import socket
import sys
import time
from typing import Annotated, TypedDict

import psycopg
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.errors import GraphDrained
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import RunControl

DB = os.environ["DATABASE_URL"]
WHERE = os.getenv("NODE_NAME", socket.gethostname())
STEP_SECONDS = float(os.getenv("STEP_SECONDS", "5"))
LEASE_SECONDS = int(os.getenv("LEASE_SECONDS", "15"))
CHECKPOINTS = os.getenv("CHECKPOINTS", "postgres")  # or "memory"
OPERATION_KEY = os.getenv("OPERATION_KEY", "on") == "on"
GRACEFUL = os.getenv("GRACEFUL", "on") == "on"
CRASH_AFTER_REFUND = os.getenv("CRASH_AFTER_REFUND", "")  # job to crash on, once
UPDATE_STEP = os.getenv("UPDATE_STEP", "update_ticket")  # the lab renames this step to imitate a new release
STEPS = ["read_ticket", "check_policy", "refund", UPDATE_STEP, "tell_customer"]
ME = f"{socket.gethostname()}:{os.getpid()}"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id text PRIMARY KEY, amount int NOT NULL, status text NOT NULL DEFAULT 'queued',
    owner text, lease_until timestamptz);
CREATE TABLE IF NOT EXISTS refunds (
    id serial PRIMARY KEY, job_id text NOT NULL, amount int NOT NULL, operation_key text UNIQUE);
CREATE TABLE IF NOT EXISTS events (
    at timestamptz DEFAULT clock_timestamp(), job_id text, step text, worker text, node text);
"""


class State(TypedDict):
    job_id: str
    amount: int
    done: Annotated[list[str], operator.add]


def connect():
    return psycopg.connect(DB, autocommit=True)


def note(job_id, step):
    print(f"{job_id} {step} on {WHERE}", flush=True)
    with connect() as db:
        db.execute("INSERT INTO events (job_id, step, worker, node) VALUES (%s, %s, %s, %s)", (job_id, step, ME, WHERE))


def slow_step(name):
    def run(state: State):
        time.sleep(STEP_SECONDS)
        note(state["job_id"], name)
        return {"done": [name]}
    return run


def refund(state: State):
    """The step with an outside effect. The key makes a repeat return the first refund."""
    time.sleep(STEP_SECONDS)
    key = f"refund:{state['job_id']}" if OPERATION_KEY else None
    with connect() as db:
        row = db.execute(
            "INSERT INTO refunds (job_id, amount, operation_key) VALUES (%s, %s, %s) "
            "ON CONFLICT (operation_key) DO NOTHING RETURNING id", (state["job_id"], state["amount"], key)).fetchone()
        first_try = db.execute("SELECT count(*) FROM events WHERE job_id = %s AND step LIKE 'refund%%'",
                               (state["job_id"],)).fetchone()[0] == 0
    note(state["job_id"], "refund" if row else "refund already done")
    if CRASH_AFTER_REFUND == state["job_id"] and first_try:
        os._exit(137)  # the refund is committed, the checkpoint is not
    return {"done": ["refund"]}


def build(checkpointer):
    graph = StateGraph(State)
    for name in STEPS:
        graph.add_node(name, refund if name == "refund" else slow_step(name))
    for a, b in zip([START, *STEPS], [*STEPS, END]):
        graph.add_edge(a, b)
    return graph.compile(checkpointer=checkpointer)


def claim():
    """Take one job that is queued, or whose owner stopped renewing its lease."""
    with connect() as db:
        return db.execute(
            """UPDATE jobs SET status = 'running', owner = %s, lease_until = now() + make_interval(secs => %s)
               WHERE id = (SELECT id FROM jobs WHERE status = 'queued' OR (status = 'running' AND lease_until < now())
                           ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED)
               RETURNING id, amount""", (ME, LEASE_SECONDS)).fetchone()


def renew(job_id):
    with connect() as db:
        kept = db.execute("UPDATE jobs SET lease_until = now() + make_interval(secs => %s) WHERE id = %s AND owner = %s",
                          (LEASE_SECONDS, job_id, ME)).rowcount
    if not kept:
        raise RuntimeError(f"{job_id}: another worker owns this job now")


def finish(job_id, status):
    with connect() as db:
        db.execute("UPDATE jobs SET status = %s, owner = NULL, lease_until = NULL WHERE id = %s AND owner = %s",
                   (status, job_id, ME))


stopping = False
control = None


def stop(*_):
    global stopping
    stopping = True
    print("SIGTERM received", flush=True)
    if control:
        control.request_drain("pod is going away")


def run(graph, job_id, amount):
    global control
    config = {"configurable": {"thread_id": job_id}}
    saved = graph.get_state(config)
    if saved.values and not saved.next:  # no step is waiting: finished, or stranded by a renamed step
        missing = [name for name in STEPS if name not in saved.values["done"]]
        finish(job_id, "needs_review" if missing else "done")
        note(job_id, f"held for review, never ran: {', '.join(missing)}" if missing else "job done")
        return
    if saved.next:
        note(job_id, f"resumed before {saved.next[0]}")
    start = None if saved.next else {"job_id": job_id, "amount": amount, "done": []}
    control = RunControl()
    if stopping:
        control.request_drain("pod is going away")
    try:
        for _ in graph.stream(start, config, control=control, durability="sync"):
            renew(job_id)
        finish(job_id, "done")
        note(job_id, "job done")
    except GraphDrained:
        finish(job_id, "queued")
        note(job_id, "handed back")
    finally:
        control = None


def main():
    if GRACEFUL:
        signal.signal(signal.SIGTERM, stop)
    with PostgresSaver.from_conn_string(DB) as saver:
        graph = build(saver if CHECKPOINTS == "postgres" else InMemorySaver())
        print(f"worker {ME} ready on {WHERE}", flush=True)
        while not stopping:
            job = claim()
            if job:
                run(graph, *job)
            else:
                time.sleep(0.5)
    print("worker stopped cleanly", flush=True)


def setup():
    with connect() as db:
        db.execute(SCHEMA)
    with PostgresSaver.from_conn_string(DB) as saver:
        saver.setup()


if __name__ == "__main__":
    setup() if sys.argv[1:] == ["setup"] else main()
