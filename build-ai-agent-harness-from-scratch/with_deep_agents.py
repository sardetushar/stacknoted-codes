from deepagents import create_deep_agent

from plain_loop import PROMPT
from policy import outcome
from with_create_agent import controls


def run(model, tools, request, approved=None):
    agent = create_deep_agent(model=model, tools=tools, system_prompt=PROMPT, middleware=controls(approved))
    messages = agent.invoke({"messages": [("user", request)]})["messages"]
    return outcome(messages), messages
