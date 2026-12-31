"""Offline LangGraph lab: persist an approval and recover a stock reservation."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, trim_messages
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.runtime import Runtime
from langgraph.store.sqlite import SqliteStore
from langgraph.types import Command, interrupt


@dataclass(frozen=True)
class Scope:
    tenant: str
    user: str
    case: str

    @property
    def namespace(self):
        return (self.tenant, self.user, "preferences")

    @property
    def thread_config(self):
        thread = json.dumps([self.tenant, self.user, self.case])
        return {"configurable": {"thread_id": thread}}

    @property
    def operation(self):
        return json.dumps([self.tenant, self.case, "reserve-dock"])


class ReservationState(MessagesState):
    quantity: int
    reply_style: str
    prompt_messages: int
    approved: bool
    receipt: str


def reserve_once(path, operation, quantity):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS reservations (
                receipt INTEGER PRIMARY KEY,
                operation TEXT NOT NULL UNIQUE,
                quantity INTEGER NOT NULL CHECK (quantity > 0)
            )
        """)
        db.execute("""
            INSERT INTO reservations(operation, quantity) VALUES (?, ?)
            ON CONFLICT(operation) DO NOTHING
        """, (operation, quantity))
        row = db.execute(
            "SELECT receipt, quantity FROM reservations WHERE operation = ?", (operation,)
        ).fetchone()
        if row[1] != quantity:
            raise ValueError(f"RES-{row[0]} already records quantity={row[1]}; requested={quantity}")
        return f"RES-{row[0]}"


def graph_for(saver, store, ledger, crash=False):
    def prepare(state: ReservationState, runtime: Runtime[Scope]):
        preference = runtime.store.get(runtime.context.namespace, "reply_style")
        window = trim_messages(
            state["messages"], strategy="last", token_counter=len,
            max_tokens=2, start_on="human",
        )
        return {
            "reply_style": preference.value["style"] if preference else "standard",
            "prompt_messages": len(window),
        }

    def review(state: ReservationState, runtime: Runtime[Scope]):
        approved = interrupt({"case": runtime.context.case, "sku": "DOCK-7", "quantity": state["quantity"]})
        if type(approved) is not bool:
            raise ValueError("An approval must be true or false")
        return {"approved": approved}

    def reserve(state: ReservationState, runtime: Runtime[Scope]):
        if not state.get("approved"):
            raise ValueError("Cannot reserve without approval")
        receipt = reserve_once(ledger, runtime.context.operation, state["quantity"])
        if crash:
            print(f"Committed {receipt}. Simulating worker exit before checkpoint.", flush=True)
            os._exit(75)
        return {"receipt": receipt}

    builder = StateGraph(ReservationState, context_schema=Scope)
    builder.add_node("prepare", prepare)
    builder.add_node("review", review)
    builder.add_node("reserve", reserve)
    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", "review")
    builder.add_conditional_edges(
        "review", lambda state: "reserve" if state["approved"] else END,
        {"reserve": "reserve", END: END},
    )
    builder.add_edge("reserve", END)
    return builder.compile(checkpointer=saver, store=store)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prefer", "start", "resume", "retry", "inspect"])
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--tenant", default="acme")
    parser.add_argument("--user", default="dev")
    parser.add_argument("--case", default="REQ-42")
    parser.add_argument("--quantity", type=int, help="Quantity proposed at the start of a thread")
    parser.add_argument("--deny", action="store_true")
    parser.add_argument("--crash-after-write", action="store_true")
    args = parser.parse_args()
    if args.quantity is not None and (args.quantity < 1 or args.step != "start"):
        parser.error("--quantity requires start and a positive integer")
    args.directory.mkdir(parents=True, exist_ok=True)
    scope = Scope(args.tenant, args.user, args.case)
    ledger = args.directory / "reservations.sqlite"
    serializer = JsonPlusSerializer(allowed_msgpack_modules=None)

    with (
        closing(sqlite3.connect(args.directory / "threads.sqlite", check_same_thread=False)) as conn,
        SqliteStore.from_conn_string(str(args.directory / "memory.sqlite")) as store,
    ):
        store.setup()
        if args.step == "prefer":
            store.put(scope.namespace, "reply_style", {"style": "compact"})
            print("Saved reply_style=compact")
            return

        saver = SqliteSaver(conn, serde=serializer)
        graph = graph_for(saver, store, ledger, args.crash_after_write)
        config = scope.thread_config
        snapshot = graph.get_state(config)
        if args.step == "inspect":
            rows = 0
            if ledger.exists():
                with closing(sqlite3.connect(ledger)) as db:
                    rows = db.execute(
                        "SELECT COUNT(*) FROM reservations WHERE operation = ?",
                        (scope.operation,),
                    ).fetchone()[0]
            print(f"next={snapshot.next} receipt={snapshot.values.get('receipt', '-')} rows={rows}")
            return

        if args.step == "start" and not snapshot.values:
            quantity = args.quantity or 1
            value = {"quantity": quantity, "messages": [
                HumanMessage(content="Check dock availability.", id="m1"),
                AIMessage(content="The fixture uses SKU DOCK-7.", id="m2"),
                HumanMessage(content=f"Reserve {quantity} of DOCK-7.", id="m3"),
                AIMessage(content="I will ask for approval.", id="m4"),
            ]}
        elif args.step == "resume" and snapshot.next == ("review",):
            value = Command(resume=not args.deny)
        elif args.step == "retry" and snapshot.next == ("reserve",):
            value = None
        else:
            parser.error(f"{args.step} cannot run from next={snapshot.next}")

        graph.invoke(value, config, context=scope, durability="sync")
        after = graph.get_state(config)
        print(
            f"history={len(after.values['messages'])} prompt={after.values['prompt_messages']}"
            f" style={after.values['reply_style']} next={after.next}"
            f" receipt={after.values.get('receipt', '-')}"
        )


if __name__ == "__main__":
    main()
