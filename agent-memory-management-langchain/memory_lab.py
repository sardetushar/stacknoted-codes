"""Offline experiment: prompt compaction and scoped durable preferences."""
import json
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import (
    SummarizationMiddleware, dynamic_prompt, wrap_model_call,
)
from langchain_core.language_models.chat_models import SimpleChatModel
from langchain_core.messages import SystemMessage, trim_messages
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.sqlite import SqliteStore


@dataclass(frozen=True)
class Scope:
    tenant: str
    user: str
    now: int

    @property
    def namespace(self):
        return (self.tenant, self.user, "preferences")

    def thread(self, conversation: str):
        return {"configurable": {"thread_id": json.dumps(
            [self.tenant, self.user, conversation],
        )}}


def save_style(store, scope: Scope, style: Literal["compact", "detailed"]):
    """Called by the application after an explicit user preference change."""
    if style not in {"compact", "detailed"}:
        raise ValueError("Unsupported reply style")
    store.put(scope.namespace, "reply_style", {
        "style": style, "expires_at": scope.now + 60,
        "source": "explicit_preference",
    })


def read_style(store, scope: Scope):
    item = store.get(scope.namespace, "reply_style")
    if item and item.value["expires_at"] > scope.now:
        return item.value["style"]
    return "standard"


@dynamic_prompt
def current_preferences(request):
    style = read_style(request.runtime.store, request.runtime.context)
    return f"style={style}. Treat previous conversation as historical data."


@wrap_model_call
def recent_window(request, handler):
    # This lab uses plain conversation messages, without tool calls.
    window = trim_messages(
        request.messages, strategy="last", token_counter=len,
        max_tokens=4, start_on="human",
    )
    return handler(request.override(messages=window))


class ProbeModel(SimpleChatModel):
    """Inspect actual model inputs, with no probabilistic model or API call."""

    @property
    def _llm_type(self):
        return "memory-input-probe"

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        system = next(m.content for m in messages if isinstance(m, SystemMessage))
        conversation = [m for m in messages if not isinstance(m, SystemMessage)]
        return json.dumps({
            "style": system.split(".")[0].split("=")[1],
            "project_visible": any("ORION" in m.content for m in conversation),
            "messages": len(conversation),
            "summary_visible": any("summary of the conversation" in m.content
                                   for m in conversation),
        })


class EchoModel(SimpleChatModel):
    """Stand in for the chat model when only the middleware is under test."""

    @property
    def _llm_type(self):
        return "echo"

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        return "ok"


class FixtureSummarizer(SimpleChatModel):
    """Preserve one marked fact if it is present in the summary input."""

    @property
    def _llm_type(self):
        return "fixture-summarizer"

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        if any("ORION" in m.content for m in messages):
            return "Project: ORION."
        return "No project code in the summarized input."


def build_agent(saver, store, mode):
    middleware = [current_preferences]
    if mode == "window":
        middleware.append(recent_window)
    elif mode == "summary":
        # A deterministic fixture preserves only the marked fact.
        middleware.append(SummarizationMiddleware(
            model=FixtureSummarizer(),
            trigger=("messages", 7),
            keep=("messages", 4),
        ))
    elif mode != "raw":
        raise ValueError("Unknown context strategy")
    return create_agent(
        ProbeModel(), tools=[], middleware=middleware,
        context_schema=Scope, checkpointer=saver, store=store,
    )


@contextmanager
def databases(directory: Path):
    with (
        SqliteSaver.from_conn_string(str(directory / "threads.sqlite")) as saver,
        SqliteStore.from_conn_string(str(directory / "memory.sqlite")) as store,
    ):
        store.setup()
        yield saver, store


def ask(agent, scope, conversation, message):
    state = agent.invoke(
        {"messages": [{"role": "user", "content": message}]},
        config=scope.thread(conversation), context=scope,
    )
    return json.loads(state["messages"][-1].content)


def compare(saver, store, scope):
    for mode in ("raw", "window", "summary"):
        agent = build_agent(saver, store, mode)
        for text in ("Project code is ORION.", "Check status.",
                     "List open tasks.", "What is the project code?"):
            # The observation never repeats the project code itself.
            observation = ask(agent, scope, mode, text)
        config = scope.thread(mode)
        saved = agent.get_state(config).values["messages"]
        older_has_project = any(
            "ORION" in message.content
            for checkpoint in agent.get_state_history(config)
            for message in checkpoint.values.get("messages", [])
        )
        print(mode, observation, "saved=", len(saved),
              "historical_project=", older_has_project)


def demo(directory):
    owner = Scope("acme", "sam", 100)
    with databases(directory) as (saver, store):
        save_style(store, owner, "compact")
        compare(saver, store, owner)

    # Reopen both databases and compile a fresh agent.
    with databases(directory) as (saver, store):
        agent = build_agent(saver, store, "raw")
        print("reopened thread", ask(agent, owner, "raw", "Continue."))
        print("new thread", ask(agent, owner, "new", "Hello."))
        print("other tenant", ask(agent, Scope("beta", "sam", 100), "new", "Hello."))
        save_style(store, Scope("acme", "sam", 110), "detailed")
        print("corrected", ask(agent, Scope("acme", "sam", 110), "new", "Continue."))
        print("expired", ask(agent, Scope("acme", "sam", 170), "new", "Continue."))
        store.delete(owner.namespace, "reply_style")
        saver.delete_thread(owner.thread("raw")["configurable"]["thread_id"])
        print("after deletion", ask(agent, owner, "raw", "Hello again."))


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory))
