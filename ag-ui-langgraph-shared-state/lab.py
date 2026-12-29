"""A single-workspace, loopback-only AG-UI + LangGraph concurrency lab."""
from copy import deepcopy
from threading import Lock, Event
from typing import TypedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os

os.environ["LANGSMITH_TRACING"] = "false"
from langgraph.graph import StateGraph, START, END
from ag_ui.core import (
    RunAgentInput, RunStartedEvent, RunFinishedEvent, RunErrorEvent,
    StateSnapshotEvent, StateDeltaEvent, EventType,
)
from ag_ui.encoder import EventEncoder


class WorkOrder:
    def __init__(self):
        self._value = {"revision": 7, "priority": "normal", "queue": "Unassigned"}
        self._lock = Lock()

    def snapshot(self):
        with self._lock:
            return deepcopy(self._value)

    def human_edit(self, expected, priority):
        if priority not in ("normal", "urgent"):
            raise ValueError("invalid priority")
        with self._lock:
            if self._value["revision"] != expected:
                return None
            self._value = {**self._value, "priority": priority, "queue": "Unassigned",
                           "revision": expected + 1}
            return deepcopy(self._value)

    def commit(self, expected, queue):
        with self._lock:
            if self._value["revision"] != expected:
                return None
            self._value = {**self._value, "queue": queue, "revision": expected + 1}
            return deepcopy(self._value)


class GraphState(TypedDict, total=False):
    revision: int
    priority: str
    queue: str
    proposed_queue: str


def propose(state: GraphState):
    # Deterministic stand-in for an agent's decision.
    return {"proposed_queue": "Escalation" if state["priority"] == "urgent" else "General"}


builder = StateGraph(GraphState)
builder.add_node("propose", propose)
builder.add_edge(START, "propose")
builder.add_edge("propose", END)
graph = builder.compile()


def run_events(order, run_input, wait_for_continue=lambda: True):
    before = order.snapshot()
    yield RunStartedEvent(type=EventType.RUN_STARTED, thread_id=run_input.thread_id,
                          run_id=run_input.run_id)
    yield StateSnapshotEvent(type=EventType.STATE_SNAPSHOT, snapshot=before)
    if run_input.state != before:
        yield RunErrorEvent(type=EventType.RUN_ERROR, code="STALE_INPUT",
                            message="Refresh the work order and retry.")
        return
    proposal = graph.invoke(before)["proposed_queue"]
    if not wait_for_continue():
        yield RunErrorEvent(type=EventType.RUN_ERROR, code="PAUSED_TIMEOUT",
                            message="No continuation received; nothing was committed.")
        return
    after = order.commit(before["revision"], proposal)
    if after is None:
        yield StateSnapshotEvent(type=EventType.STATE_SNAPSHOT, snapshot=order.snapshot())
        yield RunErrorEvent(type=EventType.RUN_ERROR, code="REVISION_CONFLICT",
                            message="Human edit preserved. Start a new run.")
        return
    yield StateDeltaEvent(type=EventType.STATE_DELTA, delta=[
        {"op": "test", "path": "/revision", "value": before["revision"]},
        {"op": "replace", "path": "/queue", "value": after["queue"]},
        {"op": "replace", "path": "/revision", "value": after["revision"]},
    ])
    yield RunFinishedEvent(type=EventType.RUN_FINISHED, thread_id=run_input.thread_id,
                           run_id=run_input.run_id)


def make_server():
    order = WorkOrder()
    pending = {}
    pending_lock = Lock()
    folder = Path(__file__).parent

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            body = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/state":
                return self.send_json(200, order.snapshot())
            files = {"/": ("index.html", "text/html"), "/client.mjs": ("client.mjs", "text/javascript"),
                     "/state.mjs": ("state.mjs", "text/javascript")}
            if self.path not in files:
                return self.send_json(404, {"error": "NOT_FOUND"})
            filename, content_type = files[self.path]
            body = (folder / filename).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Robots-Tag", "noindex, nofollow")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            except (ValueError, TypeError):
                return self.send_json(400, {"error": "INVALID_JSON"})
            if self.path == "/edit":
                try:
                    result = order.human_edit(payload["revision"], payload["priority"])
                except (KeyError, ValueError, TypeError):
                    return self.send_json(400, {"error": "INVALID_EDIT"})
                return self.send_json(200 if result else 409, result or order.snapshot())
            if self.path == "/continue":
                with pending_lock:
                    signal = pending.get(payload.get("runId"))
                    if signal:
                        signal.set()
                return self.send_json(200 if signal else 404, {"ok": bool(signal)})
            if self.path != "/agent":
                return self.send_json(404, {"error": "NOT_FOUND"})
            try:
                request = RunAgentInput.model_validate(payload)
            except ValueError:
                return self.send_json(400, {"error": "INVALID_RUN"})
            signal = Event()
            with pending_lock:
                if pending:
                    return self.send_json(409, {"error": "LAB_RUN_ALREADY_ACTIVE"})
                pending[request.run_id] = signal
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                encoder = EventEncoder()
                for event in run_events(order, request, lambda: signal.wait(30)):
                    self.wfile.write(encoder.encode(event).encode())
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass  # Refresh /state after a disconnected stream.
            finally:
                with pending_lock:
                    pending.pop(request.run_id, None)

    return ThreadingHTTPServer(("127.0.0.1", 4392), Handler)


if __name__ == "__main__":
    print("Demo: http://127.0.0.1:4392/", flush=True)
    make_server().serve_forever()
