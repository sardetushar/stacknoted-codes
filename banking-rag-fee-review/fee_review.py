from dataclasses import dataclass, replace
from datetime import date
from typing import Literal

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import BaseModel, ConfigDict, ValidationError


@dataclass(frozen=True)
class Statement:
    ref: str
    product: str
    cycle_end: date
    minimum_cents: int | None


def clause(ref, product, start, end, threshold):
    return Document(
        page_content=f"Waive monthly maintenance at a cycle minimum of USD {threshold / 100:,.2f} or more.",
        metadata=dict(ref=ref, product=product, start=date.fromisoformat(start),
                      end=date.fromisoformat(end), threshold=threshold, fee="monthly maintenance"),
    )


CATALOG = [
    clause("BASIC-1", "Basic", "2026-01-01", "2026-04-01", 50_000),
    clause("BASIC-2", "Basic", "2026-04-01", "2027-01-01", 75_000),
    clause("PLUS-1", "Plus", "2026-01-01", "2027-01-01", 90_000),
]


class FeeRetriever(BaseRetriever):
    statement: Statement
    eligible: list[Document]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        term = query.casefold().replace("service charge", "monthly maintenance")
        return [doc for doc in self.eligible if doc.metadata["fee"] in term]


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    statement_ref: str
    clause_ref: str
    outcome: Literal["waiver_condition_met", "waiver_condition_unmet"]


def open_case(statement, catalog):
    eligible = []
    for doc in catalog:
        meta = doc.metadata
        if meta["product"] == statement.product and meta["start"] <= statement.cycle_end < meta["end"]:
            eligible.append(doc)
    return FeeRetriever(statement=statement, eligible=eligible)


def evidence(retriever, question):
    statement = retriever.statement
    hits = retriever.invoke(question)
    if len(hits) != 1 or statement.minimum_cents is None:
        return None
    rule = hits[0].metadata
    met = statement.minimum_cents >= rule["threshold"]
    return Finding(statement_ref=statement.ref, clause_ref=rule["ref"],
                   outcome="waiver_condition_met" if met else "waiver_condition_unmet")


def check_proposal(raw_json, expected):
    if expected is None:
        return "needs_review"
    try:
        proposed = Finding.model_validate_json(raw_json)
    except ValidationError:
        return "needs_review"
    return "ready_for_analyst" if proposed == expected else "needs_review"


if __name__ == "__main__":
    march = Statement("ST-MAR", "Basic", date(2026, 3, 31), 60_000)
    april = replace(march, ref="ST-APR", cycle_end=date(2026, 4, 1))
    question = "Why the service charge?"
    for statement in (march, april):
        retriever = open_case(statement, CATALOG)
        for doc in retriever.invoke(question):
            print(doc.metadata["ref"], doc.page_content)
        result = evidence(retriever, question)
        print(result.model_dump_json() if result else "needs_review")
    stale = Finding(statement_ref="ST-APR", clause_ref="BASIC-1", outcome="waiver_condition_met")
    print("April proposal citing March:", check_proposal(stale.model_dump_json(), result))
