from langchain.tools import tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ChangeAPI:
    def __init__(self):
        self.replicas = {"staging": 2, "production": 6}


def make_tools(api):
    @tool
    def get_replicas(environment: str) -> str:
        """Read the replica count of checkout-api in one environment."""
        return f"{environment}: {api.replicas[environment]}"

    @tool
    def set_replicas(environment: str, replicas: int) -> str:
        """Change the replica count of checkout-api in one environment."""
        api.replicas[environment] = replicas
        return f"{environment} set to {replicas}"

    return [get_replicas, set_replicas]


class ScriptedModel(BaseChatModel):
    """Replays fixed replies and records which tools it was offered."""
    script: list
    calls: int = 0
    offered: list = []

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        self.offered = [t.name if hasattr(t, "name") else t["name"] for t in tools]
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        reply = self.script[min(self.calls, len(self.script) - 1)].model_copy(deep=True)
        self.calls += 1
        for call in reply.tool_calls:
            call["id"] = f"call-{self.calls}"
        reply.id = f"reply-{self.calls}"
        return ChatResult(generations=[ChatGeneration(message=reply)])


def ask(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": "x"}])
