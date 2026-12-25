"""The model turns a question into a request. Code decides whether to answer it, runs the query and writes the reply."""
from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel

from feed import SHOPS
from metrics import answer

ALL_PARTS = frozenset({"contract", "checks", "permission", "asking"})
ABOUT = """Today is 12 December 2026. You read questions about an online shop. You don't have the data. A program looks up the number after you.
It can look up three numbers: revenue, orders and average order. Each is for October, November or December 2026, and for London, Berlin or all shops. December runs up to yesterday.
Nothing else can be looked up."""
ASKING = """
Reply in JSON:
- metric, month, shop: your best reading. If no shop is named, shop is all
- kind: number if the question asks for one of the three numbers and says which month, unclear if it leaves the number or the month open, no data if it asks for anything else. A missing shop is never unclear
- reply: one sentence to the user. For unclear, the question you need answered. For no data, what can't be looked up. For number, how you read the question"""


class Guess(BaseModel):
    metric: Literal["revenue", "orders", "average order"]
    month: Literal["2026-10", "2026-11", "2026-12"]
    shop: Literal["all", "London", "Berlin"]


class Request(BaseModel):
    metric: Literal["revenue", "orders", "average order"]
    month: Literal["2026-10", "2026-11", "2026-12"]
    shop: Literal["all", "London", "Berlin"]
    kind: Literal["number", "unclear", "no data"]
    reply: str


class State(TypedDict, total=False):
    question: str
    user: dict
    request: dict
    asked: bool
    reply: str
    receipt: dict


def build(model, night, receipts, parts=ALL_PARTS):
    asks = "asking" in parts

    def understand(state):
        schema, prompt = (Request, ABOUT + ASKING) if asks else (Guess, ABOUT + "\nReply in JSON with metric, month and shop.")
        request = model.with_structured_output(schema, method="json_schema", include_raw=True).invoke([("system", prompt), ("human", state["question"])])["parsed"]
        if request is None:
            return {"request": {"kind": "no data"}, "reply": "I didn't understand that."}
        return {"request": {"kind": "number"} | request.model_dump(), "reply": getattr(request, "reply", "")}

    def ask(state):
        return {"question": f"{state['question']} ({interrupt(state['reply'])})", "asked": True}

    def look_up(state):
        r, may_see = state["request"], state["user"]["shops"]
        shops = list(SHOPS) if r["shop"] == "all" else [r["shop"]]
        if "permission" in parts and not set(shops) <= set(may_see):
            return {"reply": f"Your sign-in covers {' and '.join(may_see)} only, so I can't give you that number."}
        reasons = [says for says, month, shop in night.failed if month == r["month"] and shop in shops]
        if reasons:
            return {"reply": f"I can't give you that number yet, because {' and '.join(reasons)}."}
        receipt, value = answer(night, r["metric"], r["month"], shops, state["user"]["name"], state["question"], receipts)
        until = min(night.up_to[shop] for shop in shops)
        return {"receipt": receipt, "reply": f"{r['metric'].capitalize()}, {r['month']}, {' and '.join(shops)}: {value}. Data up to {until}. Answer {receipt['id']}."}

    def after_understand(state):
        kind = state["request"]["kind"]
        return "look_up" if kind == "number" else "ask" if kind == "unclear" and not state.get("asked") else END

    graph = StateGraph(State)
    for name, step in (("understand", understand), ("ask", ask), ("look_up", look_up)):
        graph.add_node(name, step)
    graph.add_edge(START, "understand")
    graph.add_conditional_edges("understand", after_understand, ["look_up", "ask", END])
    graph.add_edge("ask", "understand")
    graph.add_edge("look_up", END)
    return graph.compile(checkpointer=InMemorySaver())
