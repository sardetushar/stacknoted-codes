"""Keep an exact value in its own state field, outside the summarised messages."""
from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import SummarizationMiddleware, dynamic_prompt
from langchain_core.language_models.chat_models import SimpleChatModel
from langgraph.checkpoint.memory import InMemorySaver

CONFIG = {"configurable": {"thread_id": "sam-1"}}


class ProjectState(AgentState):
    project_code: str


@dynamic_prompt
def project_details(request):
    return f"Project code: {request.state.get('project_code', 'unknown')}"


class ShowInput(SimpleChatModel):
    """Return everything the model was sent, so we can read it."""

    @property
    def _llm_type(self):
        return "show-input"

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        return "\n".join(f"{m.type}: {m.text}" for m in messages)


def run():
    agent = create_agent(
        ShowInput(), tools=[], state_schema=ProjectState, checkpointer=InMemorySaver(),
        middleware=[project_details, SummarizationMiddleware(
            model=ShowInput(), summarizer=lambda messages: "The user asked about tasks.",
            trigger=("messages", 5), keep=("messages", 1),
        )],
    )
    agent.invoke({"messages": [{"role": "user", "content": "Start."}],
                  "project_code": "ORION"}, CONFIG)
    for text in ("Check status.", "What is the project code?"):
        state = agent.invoke({"messages": [{"role": "user", "content": text}]}, CONFIG)
    return state


if __name__ == "__main__":
    print(run()["messages"][-1].text)
