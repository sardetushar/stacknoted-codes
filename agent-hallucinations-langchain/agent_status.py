"""Read-only evidence boundary for a synthetic deployment status assistant."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from langchain.agents import create_agent
from langchain.tools import tool
from langgraph.errors import GraphRecursionError
from openai import APIError

Decision = Literal["DEPLOYED", "PENDING", "FAILED", "UNVERIFIED"]


@dataclass(frozen=True)
class Change:
    tenant: str
    change_id: str
    environment: str
    build: str


@dataclass(frozen=True)
class Observation:
    change: Change
    state: str
    read_at: datetime


def classify(expected: Change, observation: Observation | None, now: datetime) -> Decision:
    if observation is None or observation.change != expected:
        return "UNVERIFIED"
    age = now - observation.read_at
    if not timedelta(0) <= age <= timedelta(seconds=60):
        return "UNVERIFIED"
    if observation.state == "succeeded":
        return "DEPLOYED"
    if observation.state in {"accepted", "running"}:
        return "PENDING"
    if observation.state == "failed":
        return "FAILED"
    return "UNVERIFIED"


def render(change: Change, decision: Decision) -> str:
    subject = f"{change.change_id} / {change.environment} / {change.build}"
    messages = {
        "DEPLOYED": "Controller confirms the deployment succeeded.",
        "PENDING": "Deployment is pending. Check again before closing the change.",
        "FAILED": "Controller reports a failed deployment. Review the change.",
        "UNVERIFIED": "Status unverified. Check the deployment controller.",
    }
    return f"{subject}: {messages[decision]}"


def run_status(model, change: Change, lookup: Callable, clock: Callable, question: str):
    # This observation belongs to this caller's request only.
    observation = None

    @tool
    def read_deployment() -> str:
        """Read the controller status for the deployment selected by the operator."""
        nonlocal observation
        try:
            observation = lookup(change)
        except TimeoutError:
            observation = None
        return classify(change, observation, clock())

    agent = create_agent(model, tools=[read_deployment],
                         system_prompt="Read the deployment status before answering.")
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": question}]},
                              config={"recursion_limit": 8})
    except (APIError, GraphRecursionError):
        return None, "UNVERIFIED", render(change, "UNVERIFIED")

    # Keep the model draft only for this lab's comparison. The UI gets render().
    draft = result["messages"][-1].content
    decision = classify(change, observation, clock())
    return draft, decision, render(change, decision)
