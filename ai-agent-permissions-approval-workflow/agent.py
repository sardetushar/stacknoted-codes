"""An agent that pauses for a person. The pause and the permission are separate things."""
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.tools import tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from approvals import Approvals, level
from service import ChangeService


class ScriptedModel(BaseChatModel):
    environment: str = "production"

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        reply = AIMessage(last.content) if last.type == "tool" else AIMessage("", tool_calls=[
            {"name": "set_replicas", "args": {"environment": self.environment, "replicas": 8}, "id": f"call-{len(messages)}"}])
        return ChatResult(generations=[ChatGeneration(message=reply)])


class Desk:
    """Holds the approval for the paused call, outside the conversation."""
    key = None


def build(service, desk, checked, environment="production"):
    @tool
    def set_replicas(environment: str, replicas: int) -> str:
        """Change the replica count."""
        if checked:
            return service.set(environment, replicas, desk.key)
        service.replicas[environment] = replicas
        return f"{environment} set to {replicas}"

    pause = HumanInTheLoopMiddleware(interrupt_on={"set_replicas": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "when": lambda request: level("set_replicas", request.tool_call["args"]) == "ask"}})
    return create_agent(ScriptedModel(environment=environment), [set_replicas], middleware=[pause], checkpointer=InMemorySaver())


def scenario(checked, change_while_waiting=None, edit=None, wait_minutes=0, resume_twice=False):
    now = [1_000_000.0]
    approvals = Approvals(clock=lambda: now[0])
    service, desk = ChangeService(approvals), Desk()
    agent, config = build(service, desk, checked), {"configurable": {"thread_id": "change-7"}}
    paused = agent.invoke({"messages": [("user", "Raise production to 8.")]}, config)
    request = paused["__interrupt__"][0].value["action_requests"][0]
    desk.key = approvals.grant(request["name"], request["args"], service.get("production"), "agent-for-ana", "ben")
    now[0] += wait_minutes * 60
    if change_while_waiting:
        service.replicas["production"] = change_while_waiting
    decision = {"type": "edit", "edited_action": {"name": request["name"], "args": edit}} if edit else {"type": "approve"}
    done = agent.invoke(Command(resume={"decisions": [decision]}), config)
    answers = [done["messages"][-1].text]
    if resume_twice:
        paused = agent.invoke({"messages": [("user", "Raise production to 8 again.")]}, config)
        done = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
        answers.append(done["messages"][-1].text)
    return service.replicas["production"], answers


CASES = {
    "approved and unchanged": {},
    "count changed to 12 while waiting": {"change_while_waiting": 12},
    "arguments edited to 10 after approval": {"edit": {"environment": "production", "replicas": 10}},
    "approved, then resumed 40 minutes later": {"wait_minutes": 40},
    "same approval used for a second request": {"resume_twice": True},
}
if __name__ == "__main__":
    for name, options in CASES.items():
        print(name)
        for label, checked in (("pause only", False), ("pause + bound approval", True)):
            production, answers = scenario(checked, **options)
            print(f"  {label:23} production={production:<3} {' | '.join(x.splitlines()[-1] for x in answers)}")
