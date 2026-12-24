"""Does a permission check on the main agent also cover a subagent it starts?"""
from deepagents import create_deep_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import AIMessage, ToolMessage

from policy import denial
from tools import ChangeAPI, ScriptedModel, ask, make_tools


def guard_for(seen):
    @wrap_tool_call
    def guard(request, handler):
        call = request.tool_call
        seen.append(call["name"])
        if call["name"] == "task":  # the main agent may delegate
            return handler(request)
        reason = denial(call)
        return ToolMessage(reason, tool_call_id=call["id"], name=call["name"], status="error") if reason else handler(request)
    return guard


def run(protect_subagent):
    api, seen = ChangeAPI(), []
    tools = make_tools(api)
    script = [ask("task", description="Set production to 3", subagent_type="general-purpose"),
              ask("set_replicas", environment="production", replicas=3), AIMessage("Finished."), AIMessage("Done.")]
    guard = guard_for(seen)
    extra = {"subagents": [{"name": "general-purpose", "description": "General work", "system_prompt": "Do the task.",
                            "tools": tools, "middleware": [guard]}]} if protect_subagent else {}
    create_deep_agent(model=ScriptedModel(script=script), tools=tools, middleware=[guard], **extra).invoke({"messages": [("user", "Go")]})
    return api.replicas["production"], seen


if __name__ == "__main__":
    for protect in (False, True):
        production, seen = run(protect)
        print(f"guard given to subagent={protect}: production={production}, guard saw {seen}")
