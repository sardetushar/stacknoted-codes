"""Reproduce the StackNoted claims example using synthetic, whole-dollar payments."""

import sqlite3
from contextlib import closing
from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel


def sample_database():
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE claims (
        id TEXT PRIMARY KEY, reported_on TEXT NOT NULL
    );
    CREATE TABLE payments (
        id TEXT PRIMARY KEY, claim_id TEXT NOT NULL,
        paid_on TEXT NOT NULL, usd INTEGER NOT NULL
    );
    CREATE TABLE documents (
        id TEXT PRIMARY KEY, claim_id TEXT NOT NULL
    );

    INSERT INTO claims VALUES
        ('C1', '2026-11-28'), ('C2', '2026-12-01');
    INSERT INTO payments VALUES
        ('P1', 'C1', '2026-12-02', 500),
        ('P2', 'C1', '2026-12-03', 500);
    INSERT INTO documents VALUES
        ('D1', 'C1'), ('D2', 'C1'), ('D3', 'C1');
    """)
    return db


def compare_joins(db):
    """Show why document counts and repeated amounts can both skew a sum."""
    joined = db.execute("""
        SELECT COUNT(*), SUM(p.usd), SUM(DISTINCT p.usd)
        FROM payments AS p
        JOIN documents AS d ON d.claim_id = p.claim_id
    """).fetchone()
    documented = db.execute("""
        SELECT SUM(p.usd)
        FROM payments AS p
        WHERE EXISTS (
            SELECT 1 FROM documents AS d
            WHERE d.claim_id = p.claim_id
        )
    """).fetchone()[0]
    return joined, documented


period = {"start": "2026-12-01", "end": "2027-01-01"}

metrics = {
    "cash_paid": (
        "Payments made in December 2026",
        """
        SELECT claim_id, SUM(usd)
        FROM payments
        WHERE paid_on >= :start AND paid_on < :end
        GROUP BY claim_id
        """,
    ),
    "reported_claims_paid": (
        "December 2026 reports, paid through Dec 31",
        """
        SELECT c.id, COALESCE(SUM(p.usd), 0)
        FROM claims AS c
        LEFT JOIN payments AS p
          ON p.claim_id = c.id AND p.paid_on < :end
        WHERE c.reported_on >= :start
          AND c.reported_on < :end
        GROUP BY c.id
        """,
    ),
}


def measure(db, key):
    label, sql = metrics[key]
    rows = db.execute(sql, period).fetchall()
    return label, rows, sum(usd for _, usd in rows)


class Request(TypedDict, total=False):
    question: str
    metric: str
    answer: str


def scripted_plan(question, choices):
    return "clarify"


def make_graph(db, plan):
    labels = {key: value[0] for key, value in metrics.items()}

    def choose(state: Request) -> Command[Literal["query", "ask"]]:
        key = plan(state["question"], labels)
        if key == "clarify":
            return Command(goto="ask")
        if key not in metrics:
            raise ValueError("Unknown metric")
        return Command(update={"metric": key}, goto="query")

    def ask(state: Request):
        key = interrupt({
            "question": state["question"],
            "options": labels,
        })
        if key not in metrics:
            raise ValueError("Choose a listed metric")
        return {"metric": key}

    def query(state: Request):
        label, rows, total = measure(db, state["metric"])
        return {"answer": f"{label} | USD {total:,} | {rows}"}

    graph = StateGraph(Request)
    graph.add_node("choose", choose)
    graph.add_node("ask", ask)
    graph.add_node("query", query)
    graph.add_edge(START, "choose")
    graph.add_edge("ask", "query")
    graph.add_edge("query", END)
    return graph.compile(checkpointer=InMemorySaver())


class Decision(BaseModel):
    action: Literal[
        "cash_paid", "reported_claims_paid", "clarify", "unsupported"
    ]


def build_agent(db, model):
    """Use a caller-supplied chat model with structured output support."""
    router = model.with_structured_output(Decision)

    def plan(question, choices):
        decision = router.invoke([
            ("system", f"Available metrics: {choices}. "
             "Choose clarify if the intended date is ambiguous. "
             "Choose unsupported for other periods or measures."),
            ("human", question),
        ])
        if decision.action == "unsupported":
            raise ValueError("Outside the December 2026 report")
        return decision.action

    return make_graph(db, plan)


def main():
    with closing(sample_database()) as db:
        (rows, naive, distinct), documented = compare_joins(db)
        print(f"Payment-document join: {rows} rows, USD {naive:,}")
        print(f"Distinct amounts: USD {distinct:,}")
        print(f"Payments with a matching document: USD {documented:,}")
        print()
        app = make_graph(db, scripted_plan)
        question = "How much did we pay on December claims?"
        print(question)
        # Each independent conversation resumes its own checkpoint.
        for key in metrics:
            config = {"configurable": {"thread_id": key}}
            paused = app.invoke({"question": question}, config)
            options = paused["__interrupt__"][0].value["options"]
            print(f"Selected: {options[key]}")
            result = app.invoke(Command(resume=key), config)
            print(result["answer"])


if __name__ == "__main__":
    main()
