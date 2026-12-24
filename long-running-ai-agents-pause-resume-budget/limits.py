"""Do call limits survive a restart? How many calls do stacked retries make? Uses LangChain's own middleware."""
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolRetryMiddleware
from langchain.tools import tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver


class NeverDone(BaseChatModel):
    """A model that always asks for one more tool call, and counts how often it was asked."""
    count: Any  # a shared list; Any stops Pydantic from copying it
    stop_after: int = 10_000

    @property
    def _llm_type(self):
        return "never-done"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.count.append(1)
        n = len(self.count)
        message = AIMessage("giving up") if n > self.stop_after else AIMessage("", tool_calls=[{"name": "update", "args": {"item": 1}, "id": f"c{n}"}])
        return ChatResult(generations=[ChatGeneration(message=message)])


@tool
def update(item: int) -> str:
    """Update one item."""
    return "ok"


def calls_after_restarts(limit, sessions=4, saver=True):
    """Start the same job several times, as a watchdog would."""
    count, store = [], InMemorySaver() if saver else None
    for _ in range(sessions):
        agent = create_agent(NeverDone(count=count), [update], middleware=[ModelCallLimitMiddleware(**limit)], checkpointer=store)
        agent.invoke({"messages": [("user", "continue")]}, {"configurable": {"thread_id": "night-job"}, "recursion_limit": 200})
    return len(count)


class Allowance:
    """One retry allowance for the whole run, shared by every layer."""

    def __init__(self, extra):
        self.left = extra

    def spend(self):
        self.left -= 1
        return self.left >= 0


class ServiceDown(ConnectionError):
    pass


class RunStopped(Exception):
    pass


def calls_during_outage(client_tries, tool_tries, model_tries, allowance=None):
    """The service is down. Each layer tries again without knowing about the others."""
    hits = []

    def client():
        for attempt in range(client_tries):
            hits.append(1)  # the service answers 503 every time
            if allowance and not allowance.spend():
                raise RunStopped("retry allowance used up")
        raise ServiceDown

    @tool("update")
    def flaky(item: int) -> str:
        """Update one item."""
        return client()

    retry = ToolRetryMiddleware(max_retries=tool_tries - 1, retry_on=(ServiceDown,), on_failure="continue", initial_delay=0, jitter=False)
    agent = create_agent(NeverDone(count=[], stop_after=model_tries), [flaky], middleware=[retry])
    try:
        agent.invoke({"messages": [("user", "update item 1")]})
    except RunStopped:
        pass
    return len(hits)


def run():
    return {
        "limit per session (run_limit=5), 4 starts": calls_after_restarts({"run_limit": 5}),
        "limit per job (thread_limit=5), 4 starts": calls_after_restarts({"thread_limit": 5}),
        "limit per job, but nothing saved": calls_after_restarts({"thread_limit": 5}, saver=False),
        "outage, 3 layers with 3 tries each": calls_during_outage(3, 3, 3),
        "outage, one layer with 3 tries": calls_during_outage(3, 1, 1),
        "outage, 3 layers sharing 4 retries": calls_during_outage(3, 3, 3, Allowance(4)),
    }


if __name__ == "__main__":
    for name, value in run().items():
        print(f"{name:<48}{value}")
