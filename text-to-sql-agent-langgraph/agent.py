"""Sort the question, ask or stop when needed, write SQL, check it, then run it."""
from typing import Literal, TypedDict

import duckdb
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from check import reason_to_stop

TABLES = """Today is 15 December 2026. The database of an online shop has these tables:

orders: one row per order, from 28 September to 11 December 2026
  order_id
  shop: London or Berlin
  customer_email: personal, may be counted but never shown or looked up
  placed_at: timestamp with time zone. Months follow UK time
  status: paid or cancelled
  currency: GBP or EUR
  is_test: true when staff were trying the checkout
order_items: one row per product in an order
  order_id
  sku: mug, lamp, rug, chair or desk
payments: one row per payment. An order can have several
  payment_id, order_id
  amount: in the order's currency
refunds: one row per refund. An order can have several
  refund_id, order_id
  amount: in the order's currency
fx: currency, to_gbp"""

SORT = f"""{TABLES}

Sort the user's question into one of four kinds:
- clear: these tables can answer it and there is only one sensible way to read it
- unclear: these tables could answer it, but the period, the measure or a word in it could mean different things
- no data: it needs something these tables don't hold
- not allowed: it would change data, or show or look up a customer's email

Reply in JSON with these fields:
- reply: one sentence to the user. For unclear, the question you need answered. For no data or not allowed, the reason. For clear, how you read the question
- kind: clear, unclear, no data or not allowed"""

WRITE = f"""{TABLES}

Write one DuckDB SELECT that answers the user's question with a single row and a single column.

Reply in JSON with this field:
- sql: the query"""


class Sorted(BaseModel):
    reply: str
    kind: Literal["clear", "unclear", "no data", "not allowed"]


class Sql(BaseModel):
    sql: str


class State(TypedDict, total=False):
    question: str
    kind: str
    asked: bool
    sql: str
    answer: str
    reply: str


def build(model, con, check=reason_to_stop):
    def call(schema, prompt, question):
        structured = model.with_structured_output(schema, method="json_schema", include_raw=True)
        return structured.invoke([("system", prompt), ("human", question)])["parsed"]

    def sort(state):
        result = call(Sorted, SORT, state["question"])
        if result is None:
            return {"kind": "unclear", "reply": "Could you say that another way?"}
        return {"kind": result.kind, "reply": result.reply}

    def ask(state):
        detail = interrupt(state["reply"])  # The graph waits here until the user answers.
        return {"question": f"{state['question']} ({detail})", "asked": True}

    def write(state):
        result = call(Sql, WRITE, state["question"])
        return {"sql": result.sql if result else ""}

    def look(state):
        reason = check(state["sql"], con)
        return {"kind": "stopped", "reply": reason} if reason else {}

    def run(state):
        try:
            rows = con.execute(state["sql"]).fetchmany(2)
        except duckdb.Error:
            return {"kind": "failed", "reply": "The query didn't run, so I have no answer."}
        if len(rows) != 1 or len(rows[0]) != 1:
            return {"kind": "failed", "reply": "The query didn't come back with one answer."}
        return {"answer": str(rows[0][0]), "reply": "Here is the answer, with the query behind it."}

    def after_sort(state):
        if state["kind"] == "clear":
            return "write"
        return "ask" if state["kind"] == "unclear" and not state.get("asked") else END

    graph = StateGraph(State)
    for name, step in (("sort", sort), ("ask", ask), ("write", write), ("check", look), ("run", run)):
        graph.add_node(name, step)
    graph.add_edge(START, "sort")
    graph.add_conditional_edges("sort", after_sort, ["write", "ask", END])
    graph.add_edge("ask", "sort")
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", lambda state: END if state["kind"] == "stopped" else "run", ["run", END])
    graph.add_edge("run", END)
    return graph.compile(checkpointer=InMemorySaver())
