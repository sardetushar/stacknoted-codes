"""One worker process: python worker.py FOLDER STRATEGY CRASH CLOCK. It resumes the run if one was saved."""
import os
import sys
import uuid
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from bank import Bank

folder, strategy, crash, clock = Path(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4])
bank = Bank(folder / "bank.db", clock)


class Run(TypedDict, total=False):
    invoice: str
    amount: int
    key: str
    receipt: int


def prepare(state):
    return {"key": str(uuid.uuid4())}


def pay(state):
    if crash == "before":
        os._exit(1)
    invoice, amount = state["invoice"], state["amount"]
    if strategy == "no key":
        receipt = bank.pay(invoice, amount)
    elif strategy == "new key each try":
        receipt = bank.pay(invoice, amount, str(uuid.uuid4()))
    elif strategy == "saved key":
        receipt = bank.pay(invoice, amount, state["key"])
    else:  # look first, then use the saved key
        receipt = bank.find(invoice) or bank.pay(invoice, amount, state["key"])
    if crash == "after":
        os._exit(1)  # the bank has the money, and this worker never writes it down
    return {"receipt": receipt}


graph = StateGraph(Run)
graph.add_node("prepare", prepare)
graph.add_node("pay", pay)
graph.add_edge(START, "prepare")
graph.add_edge("prepare", "pay")
graph.add_edge("pay", END)

with SqliteSaver.from_conn_string(str(folder / "runs.db")) as saver:
    app = graph.compile(checkpointer=saver)
    config = {"configurable": {"thread_id": "invoice-771"}}
    saved = app.get_state(config).next
    result = app.invoke(None if saved else {"invoice": "771", "amount": 450}, config, durability="sync")
    print("resumed" if saved else "started", "receipt", result["receipt"])
