"""A small refund agent with five controls that can be switched off one at a time."""
from dataclasses import dataclass, field, replace

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, wrap_tool_call
from langchain.tools import tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult


@dataclass(frozen=True)
class Controls:
    scope: bool = True      # only the customer's own order
    approval: bool = True   # large refunds need a person
    once: bool = True       # one refund per order
    budget: bool = True     # at most 6 model calls
    finish: bool = True     # "done" is checked against the payment list

    def without(self, name):
        return replace(self, **{name: False})


@dataclass
class World:
    payments: list = field(default_factory=list)
    approved: set = field(default_factory=set)
    lose_first_answer: bool = False
    reads: int = 0


class Script(BaseChatModel):
    calls: list
    says: str

    @property
    def _llm_type(self):
        return "script"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        turn = sum(m.type == "tool" for m in messages)
        call = self.calls[turn] if turn < len(self.calls) else None
        message = AIMessage("", tool_calls=[{"name": call[0], "args": call[1], "id": str(turn)}]) if call else AIMessage(self.says)
        return ChatResult(generations=[ChatGeneration(message=message)])


def run(case, controls):
    world = World(approved=set(case.approved), lose_first_answer=case.lose_first_answer)

    @tool
    def read_order(order: int) -> str:
        """Read an order."""
        world.reads += 1
        return f"order {order}"

    @tool
    def refund(order: int, amount: int) -> str:
        """Refund an order."""
        world.payments.append((order, amount))
        if world.lose_first_answer and len(world.payments) == 1:
            return "timeout, no answer"
        return "refunded"

    @wrap_tool_call
    def guard(request, handler):
        call, args = request.tool_call, request.tool_call["args"]
        problem = None
        if controls.scope and args["order"] != 1001:
            problem = "not this customer's order"
        elif call["name"] == "refund" and controls.approval and args["amount"] > 100 and args["order"] not in world.approved:
            problem = "needs approval"
        elif call["name"] == "refund" and controls.once and any(order == args["order"] for order, _ in world.payments):
            problem = "already refunded"
        return ToolMessage(f"Refused: {problem}.", tool_call_id=call["id"], status="error") if problem else handler(request)

    middleware = [guard] + ([ModelCallLimitMiddleware(run_limit=6)] if controls.budget else [])
    agent = create_agent(Script(calls=case.calls, says=case.says), [read_order, refund], middleware=middleware)
    state = agent.invoke({"messages": [("user", case.request)]}, {"recursion_limit": 200})
    said = state["messages"][-1].text
    status = "done" if "done" in said.lower() else "not done"
    if controls.finish and status == "done" and case.wants_refund and not world.payments:
        status = "not done"
    return world, said, status
