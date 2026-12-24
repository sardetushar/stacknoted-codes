"""The agent's tool fetches its own token. The model never sees one."""
from dataclasses import dataclass

from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from tokens import AGENT, ORDERS, Issuer, Service


@dataclass
class Session:
    user_token: str
    issuer: Issuer
    orders: Service


@tool
def read_order(number: int, runtime: ToolRuntime[Session]) -> str:
    """Read one order."""
    s = runtime.context
    token = s.issuer.exchange(s.user_token, s.issuer.workload(AGENT), ORDERS, "orders:read")
    return s.orders.call(token, f"read {number}", "orders:read")


class Script(BaseChatModel):
    @property
    def _llm_type(self):
        return "script"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        answered = messages[-1].type == "tool"
        message = AIMessage("Order 1042 read." if answered else "", tool_calls=[] if answered else [{"name": "read_order", "args": {"number": 1042}, "id": "1"}])
        return ChatResult(generations=[ChatGeneration(message=message)])


def run():
    issuer = Issuer()
    session = Session(issuer.sign_in("ana", AGENT, "orders:read"), issuer, Service(issuer.public, ORDERS))
    state = create_agent(Script(), [read_order], context_schema=Session).invoke({"messages": [("user", "Summarise order 1042")]}, context=session)
    return state["messages"], session


if __name__ == "__main__":
    messages, session = run()
    print("orders log:", session.orders.log[0])
    print("token in the conversation:", any("eyJ" in str(m) for m in messages))
