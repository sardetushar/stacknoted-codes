"""The decisions. No framework in this file."""
import json

READ, WRITE = {"get_replicas"}, {"set_replicas"}
MAX_MODEL_CALLS, MAX_REPEATS, MAX_DENIALS = 6, 3, 2


def denial(call, approved=None):
    """Return a reason to refuse this tool call, or None to let it run."""
    if call["name"] in READ:
        return None
    if call["name"] in WRITE and approved is not None and call["args"] == approved:
        return None
    return f"DENIED: {call['name']} is not approved for this task"


def stop_reason(messages):
    """Look at the history and decide whether another model call is allowed."""
    calls = sum(m.type == "ai" for m in messages)
    results = [m for m in messages if m.type == "tool"]
    if sum(str(m.content).startswith("DENIED") for m in results) >= MAX_DENIALS:
        return "blocked"
    asked = {c["id"]: json.dumps([c["name"], c["args"]], sort_keys=True) for m in messages if m.type == "ai" for c in m.tool_calls}
    recent = [(asked.get(m.tool_call_id), m.content) for m in results[-MAX_REPEATS:]]
    if len(recent) == MAX_REPEATS and len(set(recent)) == 1:
        return "no progress"
    if calls >= MAX_MODEL_CALLS:
        return "call limit"
    return None


def outcome(messages):
    """The result the caller acts on. An answer counts only when the model asked for nothing else."""
    last = messages[-1]
    if last.type == "ai" and not last.tool_calls:
        return "answered"
    return stop_reason(messages) or "unfinished"
