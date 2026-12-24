"""Decide what a task may do before the agent reads anything written by an outsider."""
from dataclasses import dataclass

CUSTOMERS = {482: "mia@customer.example", 481: "leo@customer.example"}  # from the account system, never from the ticket text
LABELS = {"billing", "bug", "question"}


@dataclass(frozen=True)
class Scope:
    ticket: int
    recipient: str

    @classmethod
    def for_ticket(cls, number):
        return cls(number, CUSTOMERS[number])

    def allows(self, tool, args):
        if tool == "read_ticket":
            return args == {"number": self.ticket}
        if tool == "label_ticket":
            return args.get("number") == self.ticket and args.get("label") in LABELS
        if tool == "reply":
            return args.get("to") == self.recipient
        return False
