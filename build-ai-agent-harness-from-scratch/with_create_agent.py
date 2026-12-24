from langchain.agents import create_agent
from langchain.agents.middleware import before_model, wrap_tool_call
from langchain.messages import ToolMessage

from plain_loop import PROMPT
from policy import denial, outcome, stop_reason


def controls(approved=None):
    @before_model(can_jump_to=["end"])
    def stop(state, runtime):
        return {"jump_to": "end"} if stop_reason(state["messages"]) else None

    @wrap_tool_call
    def guard(request, handler):
        call = request.tool_call
        reason = denial(call, approved)
        try:
            return ToolMessage(reason, tool_call_id=call["id"], name=call["name"], status="error") if reason else handler(request)
        except Exception as error:
            return ToolMessage(f"ERROR: {type(error).__name__}", tool_call_id=call["id"], name=call["name"], status="error")

    return [stop, guard]


def run(model, tools, request, approved=None):
    agent = create_agent(model, tools, system_prompt=PROMPT, middleware=controls(approved))
    messages = agent.invoke({"messages": [("user", request)]})["messages"]
    return outcome(messages), messages
