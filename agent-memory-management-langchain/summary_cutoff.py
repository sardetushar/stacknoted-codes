"""Does the first message of a long chat reach the summariser at all?

Runs LangChain's real SummarizationMiddleware. The summariser is a plain
function that records what it was handed, so no language model is involved.
"""
from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.messages.utils import count_tokens_approximately

from memory_lab import EchoModel

FILLER = "The export job finished and the row counts matched the source table. "


def long_chat(turns=40, repeat=14):
    messages = [HumanMessage("Project code is ORION."), AIMessage("Noted.")]
    for number in range(turns):
        messages.append(HumanMessage(f"Check {number}. " + FILLER * repeat))
        messages.append(AIMessage(f"Check {number} recorded."))
    messages.append(HumanMessage("What is the project code?"))
    return messages


def run(limit="default", messages=None):
    messages = messages or long_chat()
    received = []

    def record(batch):
        received.extend(batch)
        return "Summary text."

    options = {} if limit == "default" else {"trim_tokens_to_summarize": limit}
    agent = create_agent(EchoModel(), tools=[], middleware=[
        SummarizationMiddleware(
            model=EchoModel(), summarizer=record,
            trigger=("tokens", 8000), keep=("messages", 5), **options,
        ),
    ])
    agent.invoke({"messages": messages})
    return {
        "chat_tokens": count_tokens_approximately(messages),
        "older_messages": len(messages) - 5,
        "reached_summariser": len(received),
        "tokens_reached": count_tokens_approximately(received),
        "orion_reached": any("ORION" in m.text for m in received),
    }


if __name__ == "__main__":
    for limit in ("default", 12000, None):
        print(limit, run(limit))
