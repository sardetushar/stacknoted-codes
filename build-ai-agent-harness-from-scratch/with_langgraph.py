from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph

from plain_loop import PROMPT, run_tool
from policy import denial, outcome, stop_reason


def build(model, tools, approved=None):
    known, model = {t.name: t for t in tools}, model.bind_tools(tools)

    def think(state):
        return {"messages": [model.invoke([SystemMessage(PROMPT), *state["messages"]])]}

    def act(state):
        results = []
        for call in state["messages"][-1].tool_calls:
            reason = denial(call, approved)
            results.append(ToolMessage(reason, tool_call_id=call["id"], name=call["name"], status="error") if reason
                           else run_tool(known[call["name"]], call))
        return {"messages": results}

    graph = StateGraph(MessagesState)
    graph.add_node("think", think)
    graph.add_node("act", act)
    graph.add_edge(START, "think")
    graph.add_conditional_edges("think", lambda s: "act" if s["messages"][-1].tool_calls else END, ["act", END])
    graph.add_conditional_edges("act", lambda s: END if stop_reason(s["messages"]) else "think", ["think", END])
    return graph.compile()


def run(model, tools, request, approved=None):
    messages = build(model, tools, approved).invoke({"messages": [("user", request)]})["messages"]
    return outcome(messages), messages
