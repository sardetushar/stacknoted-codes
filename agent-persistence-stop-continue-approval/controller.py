"""A bounded, offline coding-agent controller built with LangGraph."""
from dataclasses import dataclass, field
from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph


@dataclass
class Sandbox:
    """Synthetic application state, owned by the service."""
    patched: bool = False
    verified: bool = False
    released: bool = False
    transient_failures: int = 0
    deny_patch: bool = False
    audit: list[str] = field(default_factory=list)

    def snapshot(self):
        return (self.patched, self.verified, self.released)

    def execute(self, action):
        self.audit.append(action)
        if action == "patch":
            if self.deny_patch:
                return "DENIED"
            if self.transient_failures:
                self.transient_failures -= 1
                return "TRANSIENT"
            self.patched = True
        elif action == "verify" and self.patched:
            self.verified = True
        elif action == "publish" and self.verified:
            self.released = True
        return "OK"


class State(TypedDict):
    proposals: list[str]
    steps: int
    stagnant: int
    budget: int
    status: str
    release_required: bool
    release_approved: bool


def build_controller(service):
    @tool
    def patch() -> str:
        """Apply the authorized synthetic patch."""
        return service.execute("patch")

    @tool
    def verify() -> str:
        """Verify the patched synthetic artifact."""
        return service.execute("verify")

    @tool
    def publish() -> str:
        """Simulate an authorized release after verification."""
        return service.execute("publish")

    tools = {t.name: t for t in (patch, verify, publish)}

    def complete(state):
        patched, verified, released = service.snapshot()
        return patched and verified and (released or not state["release_required"])

    def step(state):
        if complete(state):
            return {"status": "COMPLETE"}
        if state["steps"] >= state["budget"]:
            return {"status": "BUDGET_EXHAUSTED"}
        if state["steps"] >= len(state["proposals"]):
            return {"status": "NO_PROPOSAL"}

        action = state["proposals"][state["steps"]]
        updates = {"steps": state["steps"] + 1}
        if action == "publish":
            if not state["release_required"]:
                return {**updates, "status": "OUT_OF_SCOPE"}
            if not state["release_approved"]:
                return {**updates, "status": "WAIT_APPROVAL"}
        if action not in tools and action != "finish":
            return {**updates, "status": "OUT_OF_SCOPE"}

        before = service.snapshot()
        result = tools[action].invoke({}) if action in tools else "FINISH_CLAIM"
        if result == "DENIED":
            return {**updates, "status": "DENIED"}
        if complete(state):
            return {**updates, "status": "COMPLETE"}

        stagnant = state["stagnant"] + 1 if service.snapshot() == before else 0
        status = "NO_PROGRESS" if stagnant >= 2 else "CONTINUE"
        if status == "CONTINUE" and updates["steps"] >= state["budget"]:
            status = "BUDGET_EXHAUSTED"
        return {**updates, "stagnant": stagnant, "status": status}

    graph = StateGraph(State)
    graph.add_node("step", step)
    graph.add_edge(START, "step")
    graph.add_conditional_edges("step", lambda s: s["status"] == "CONTINUE",
                                {True: "step", False: END})
    return graph.compile()


def run(proposals, *, service=None, budget=6, release_required=False,
        release_approved=False):
    service = service if service is not None else Sandbox()
    state = build_controller(service).invoke({
        "proposals": proposals, "steps": 0, "stagnant": 0,
        "budget": budget, "status": "CONTINUE",
        "release_required": release_required, "release_approved": release_approved,
    }, config={"recursion_limit": max(10, budget + 3)})
    return state["status"], service.audit


if __name__ == "__main__":
    for label, proposals, kwargs in [
        ("Early finish", ["finish", "patch", "verify"], {}),
        ("Retry", ["patch", "patch", "verify"], {"service": Sandbox(transient_failures=1)}),
        ("Approval", ["patch", "verify", "publish"], {"release_required": True}),
        ("Denial", ["patch", "patch"], {"service": Sandbox(deny_patch=True)}),
        ("Stalled", ["finish", "finish", "patch"], {}),
        ("Budget", ["patch", "verify"], {"budget": 1}),
    ]:
        print(label, "->", run(proposals, **kwargs))
