"""Restock desk lamps: two agents gather facts, a person approves, a third agent orders."""
import operator
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send, interrupt

from parts import Access, Approvals, Audit, Supplier


@dataclass
class Desk:
    supplier: Supplier = field(default_factory=Supplier)
    stock: int = 4
    now: int = 0
    retries: int = 2  # for the whole run
    audit: Audit = field(default_factory=Audit)
    access: Access = field(default_factory=Access)
    approvals: Approvals = field(default_factory=Approvals)

    def note(self, who, did, **facts):
        self.audit.add(self.now, who, did, **facts)


class Run(TypedDict, total=False):
    want: int
    facts: Annotated[dict, operator.or_]
    proposal: dict
    reference: str
    refused: int
    status: str


def build(desk):
    def gather(state):
        return [Send("worker", {"agent": "stock-agent", "action": "read stock"}), Send("worker", {"agent": "price-agent", "action": "read price"})]

    def worker(job):
        agent, action = job["agent"], job["action"]
        while desk.access.allows(agent, action):
            try:
                value = desk.stock if agent == "stock-agent" else desk.supplier.quote()
                desk.note(agent, action, result=value)
                return {"facts": {agent: value}}
            except ConnectionError as error:
                desk.note(agent, "failed", reason=str(error))
                desk.retries -= 1
                if desk.retries < 0:
                    break
        return {"facts": {agent: None}}

    def propose(state):
        stock, price = state["facts"]["stock-agent"], state["facts"]["price-agent"]
        if stock is None or price is None:
            desk.note("harness", "stopped", reason="a fact is missing")
            return {"status": "stopped: a fact is missing"}
        lamps = state["want"] - stock
        return {"proposal": {"order": "desk lamps", "count": lamps, "price": price, "total": lamps * price}, "reference": "restock-2026-12-24", "status": "waiting"}

    def approve(state):
        by = interrupt(state["proposal"])  # the run is saved here until a person answers
        desk.approvals.grant(state["proposal"], by, desk.now)
        desk.note(by, "approved", **state["proposal"])
        return {"status": "approved"}

    def order(state):
        desk.now += getattr(desk, "delay", 0)
        desk.delay = 0
        proposal, reference = state["proposal"], state["reference"]
        problem = None
        if not desk.access.allows("order-agent", "place order"):
            problem = "access removed"
        elif desk.supplier.price != proposal["price"]:
            problem = "price changed"
        else:
            answer = desk.approvals.use(proposal, desk.now)
            problem = None if answer == "ok" else answer
        if problem:
            desk.note("order-agent", "refused", reason=problem)
            return {"status": f"refused: {problem}", "refused": state.get("refused", 0) + 1}
        try:
            receipt = desk.supplier.find(reference) or desk.supplier.place(reference, proposal["count"], proposal["price"])
        except TimeoutError:
            desk.note("order-agent", "no answer", reference=reference)
            receipt = desk.supplier.find(reference)
        desk.note("order-agent", "ordered" if receipt else "outcome unknown", receipt=receipt, reference=reference)
        return {"status": f"ordered {receipt}" if receipt else "unknown: ask the supplier"}

    def after_order(state):
        if state.get("refused", 0) > 2 or "access" in state["status"]:
            return END
        return "again" if "refused" in state["status"] else END

    graph = StateGraph(Run)
    for name, step in (("worker", worker), ("propose", propose), ("approve", approve), ("order", order)):
        graph.add_node(name, step)
    graph.add_node("again", lambda state: {})
    graph.add_conditional_edges(START, gather, ["worker"])
    graph.add_edge("worker", "propose")
    graph.add_conditional_edges("propose", lambda s: "approve" if s["status"] == "waiting" else END, ["approve", END])
    graph.add_edge("approve", "order")
    graph.add_conditional_edges("order", after_order, ["again", END])
    graph.add_conditional_edges("again", gather, ["worker"])
    return graph.compile(checkpointer=InMemorySaver())


def run(desk, before_order=None):
    """Ben approves each time he is asked. before_order runs while the first approval is waiting to be used."""
    app, config, asked = build(desk), {"configurable": {"thread_id": "restock"}}, []
    state = app.invoke({"want": 44}, config)
    while "__interrupt__" in state:
        asked.append(state["__interrupt__"][0].value)
        if before_order:
            before_order(desk)
            before_order = None
        state = app.invoke(Command(resume="ben"), config)
    return {"status": state["status"], "orders": len(desk.supplier.orders), "asked": len(asked), "log lines": len(desk.audit.lines), "log intact": desk.audit.intact()}
