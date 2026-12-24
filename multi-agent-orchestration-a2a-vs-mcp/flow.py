"""A LangGraph coordinator that sends two tasks out together and joins what comes back."""
import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from handoff import Coordinator, Task


class Plan(TypedDict, total=False):
    guests: int
    replies: Annotated[list, operator.add]
    summary: dict


def menu_supplier(task, guests):
    return {"price": guests * 52.5}


def venue_agent(task, guests):
    if guests > 100:
        raise RuntimeError("no hall for that many guests")
    return {"price": 1500.0}


WORKERS = {"menu-supplier": menu_supplier, "venue-agent": venue_agent}


def build(coordinator):
    def split(state):
        jobs = [coordinator.assign(Task(id=f"price-{name}", customer="noor", assigned_to=name, goal=f"Price for {state['guests']} guests", plan_version=coordinator.version, due=60)) for name in WORKERS]
        return [Send("work", {"task": job, "guests": state["guests"]}) for job in jobs]

    def work(job):
        task = job["task"]
        base = {"task_id": task.id, "customer": task.customer, "plan_version": task.plan_version}
        try:
            payload = {**base, "status": "done", **WORKERS[task.assigned_to](task, job["guests"])}
        except RuntimeError as error:
            payload = {**base, "status": "failed", "note": str(error)}
        return {"replies": [(task.assigned_to, payload)]}

    def join(state):
        answers = {sender: coordinator.receive(sender, payload, 10) for sender, payload in state["replies"]}
        missing = [t.assigned_to for t in coordinator.tasks.values() if t.id not in coordinator.accepted]
        total = None if missing else sum(r.price for r in coordinator.accepted.values())
        return {"summary": {"answers": answers, "missing": missing, "total": total}}

    graph = StateGraph(Plan)
    graph.add_node("work", work)
    graph.add_node("join", join)
    graph.add_conditional_edges(START, split, ["work"])
    graph.add_edge("work", "join")
    graph.add_edge("join", END)
    return graph.compile()


if __name__ == "__main__":
    for guests in (80, 140):
        print(guests, "guests:", build(Coordinator()).invoke({"guests": guests})["summary"])
