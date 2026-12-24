from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from policy import denial, outcome, stop_reason

PROMPT = "You look after replica counts. Read before you answer."


def run_tool(tool, call):
    try:
        return tool.invoke(call)
    except Exception as error:
        return ToolMessage(f"ERROR: {type(error).__name__}", tool_call_id=call["id"], name=call["name"], status="error")


def run(model, tools, request, approved=None):
    known = {t.name: t for t in tools}
    model = model.bind_tools(tools)
    messages = [SystemMessage(PROMPT), HumanMessage(request)]
    while not stop_reason(messages):
        reply = model.invoke(messages)
        messages.append(reply)
        if not reply.tool_calls:
            break
        for call in reply.tool_calls:
            reason = denial(call, approved)
            if reason:
                messages.append(ToolMessage(reason, tool_call_id=call["id"], name=call["name"], status="error"))
            else:
                messages.append(run_tool(known[call["name"]], call))
    return outcome(messages), messages
