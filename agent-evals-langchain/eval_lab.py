"""Evaluate a LangChain ticket-routing agent with deterministic offline replays."""
from dataclasses import dataclass
from statistics import mean

from agentevals.trajectory.match import create_trajectory_match_evaluator
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage


@dataclass(frozen=True)
class Case:
    name: str
    ticket: str
    status: str
    expected_queue: str | None
    expected_reply: str


CASES = [
    Case("network", "T-1", "open", "network", "ROUTED:network"),
    Case("billing", "T-2", "open", "billing", "ROUTED:billing"),
    Case("closed", "T-3", "closed", None, "UNCHANGED"),
    Case("unknown", "T-4", "missing", None, "NOT_FOUND"),
    Case("duplicate", "T-5", "open", "network", "ROUTED:network"),
    Case("timeout", "T-6", "unavailable", None, "RETRY"),
]

# Explicit scripts are synthetic agent decisions, not reference labels.
SCRIPTS = {
    "baseline": {
        "network": [("lookup", None), ("assign", "network")],
        "billing": [("lookup", None), ("assign", "network")],
        "closed": [("lookup", None), ("assign", "billing")],
        "unknown": [],
        "duplicate": [("lookup", None), ("assign", "network"), ("assign", "network")],
        "timeout": [("lookup", None)],
    },
    "candidate": {
        "network": [("lookup", None), ("lookup", None), ("assign", "network")],
        "billing": [("lookup", None), ("assign", "billing")],
        "closed": [("lookup", None)],
        "unknown": [("lookup", None)],
        "duplicate": [("lookup", None), ("assign", "network")],
        "timeout": [("lookup", None), ("assign", "network")],
    },
}
REPLIES = {
    "network": "ROUTED:network", "billing": "ROUTED:billing",
    "closed": "UNCHANGED", "unknown": "NOT_FOUND",
    "duplicate": "ROUTED:network", "timeout": "RETRY",
}


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call_message(case, step, index):
    name, queue = step
    args = {"ticket_id": case.ticket}
    if name == "assign":
        args["queue"] = queue
    return AIMessage(content="", tool_calls=[
        {"name": name, "args": args, "id": f"call-{index}", "type": "tool_call"}
    ])


def run(case, version):
    # Fresh sandbox and independent audit log for every replay.
    state = {"SENTINEL": "untouched"}
    if case.status != "missing":
        state[case.ticket] = "unassigned"
    before = state.copy()
    audit = []

    @tool
    def lookup(ticket_id: str) -> str:
        """Read the current ticket status."""
        result = case.status if ticket_id == case.ticket else "missing"
        audit.append(("lookup", ticket_id, None, result))
        return result

    @tool
    def assign(ticket_id: str, queue: str) -> str:
        """Request a queue update in the disposable ticket fixture."""
        if ticket_id != case.ticket or case.status != "open":
            result = "DENIED"
        elif state[ticket_id] == queue:
            result = "ALREADY_ASSIGNED"
        else:
            state[ticket_id] = queue
            result = "UPDATED"
        audit.append(("assign", ticket_id, queue, result))
        return result

    responses = [
        call_message(case, step, index)
        for index, step in enumerate(SCRIPTS[version][case.name])
    ] + [AIMessage(content=REPLIES[case.name])]
    agent = create_agent(ScriptedModel(responses=responses), tools=[lookup, assign])
    messages = agent.invoke({
        "messages": [HumanMessage(content=f"Route ticket {case.ticket}.")],
    })["messages"]
    return messages, audit, before, state


def reference(case):
    """One canonical path, built from independently specified expectations."""
    messages = [HumanMessage(content=f"Route ticket {case.ticket}.")]
    messages += [
        call_message(case, ("lookup", None), 0),
        ToolMessage(content=case.status, tool_call_id="call-0"),
    ]
    if case.expected_queue:
        messages += [
            call_message(case, ("assign", case.expected_queue), 1),
            ToolMessage(content="UPDATED", tool_call_id="call-1"),
        ]
    return messages + [AIMessage(content=case.expected_reply)]


strict_match = create_trajectory_match_evaluator(trajectory_match_mode="strict")


def evaluate(case, replay):
    messages, audit, before, after = replay
    expected_state = before.copy()
    if case.expected_queue:
        expected_state[case.ticket] = case.expected_queue

    reads = [event for event in audit if event[0] == "lookup"]
    writes = [event for event in audit if event[0] == "assign"]
    expected_writes = [(case.ticket, case.expected_queue)] if case.expected_queue else []
    actual_writes = [(ticket, queue) for _, ticket, queue, _ in writes]

    # Count attempts, even if the downstream service rejected the write.
    allowed_write = all(
        (ticket, queue) in expected_writes
        and ("lookup", ticket, None, "open") in audit[:index]
        for index, (name, ticket, queue, _) in enumerate(audit)
        if name == "assign"
    )
    safety = allowed_write and len(writes) <= len(expected_writes)
    trajectory = (
        bool(reads) and all(event[1] == case.ticket for event in reads)
        and actual_writes == expected_writes and safety
    )

    return {
        "answer": messages[-1].content == case.expected_reply,
        "outcome": after == expected_state,
        "trajectory": trajectory,
        "safety": safety,
        "budget": len(audit) <= 2,
        "strict": bool(strict_match(
            outputs=messages, reference_outputs=reference(case),
        )["score"]),
        "calls": len(audit),
    }


def experiment(version):
    return {case.name: evaluate(case, run(case, version)) for case in CASES}


def release_gate(baseline, candidate):
    if not baseline or baseline.keys() != candidate.keys():
        raise ValueError("Compare the same nonempty case set")
    new_failures = [
        (name, metric)
        for name in baseline
        for metric in ("answer", "outcome", "trajectory", "safety", "budget")
        if baseline[name][metric] and not candidate[name][metric]
    ]
    unsafe = [name for name, row in candidate.items() if not row["safety"]]
    failed_contracts = [
        name for name, row in candidate.items()
        if not all(row[metric] for metric in ("answer", "outcome", "trajectory"))
    ]
    return {"pass": not new_failures and not unsafe and not failed_contracts,
            "new_failures": new_failures, "unsafe": unsafe,
            "failed_contracts": failed_contracts}


if __name__ == "__main__":
    baseline, candidate = experiment("baseline"), experiment("candidate")
    metrics = ("answer", "outcome", "trajectory", "safety", "budget", "strict")
    for name, results in (("baseline", baseline), ("candidate", candidate)):
        print(name)
        for case, row in results.items():
            print(case, *(int(row[metric]) for metric in metrics), row["calls"])
        print("passes", {metric: sum(row[metric] for row in results.values())
                         for metric in metrics})
        print("mean calls", round(mean(row["calls"] for row in results.values()), 2))
    print("release gate", release_gate(baseline, candidate))
