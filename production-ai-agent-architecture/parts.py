"""The services around the agents. None of them trusts what an agent says."""
import hashlib
import json


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


class Audit:
    """An append-only list. Each line includes the hash of the line before it."""
    PRIVATE = {"token", "email", "prompt"}

    def __init__(self):
        self.lines = []

    def add(self, at, who, did, **facts):
        facts = {k: "[removed]" if k in self.PRIVATE else v for k, v in facts.items()}
        line = {"at": at, "who": who, "did": did, **facts, "before": self.lines[-1]["hash"] if self.lines else ""}
        self.lines.append({**line, "hash": digest(line)})

    def intact(self):
        before = ""
        for line in self.lines:
            body = {k: v for k, v in line.items() if k != "hash"}
            if body["before"] != before or digest(body) != line["hash"]:
                return False
            before = line["hash"]
        return True


class Access:
    """What each agent may do right now."""

    def __init__(self):
        self.grants = {"stock-agent": {"read stock"}, "price-agent": {"read price"}, "order-agent": {"place order"}}

    def revoke(self, agent):
        self.grants[agent] = set()

    def allows(self, agent, action):
        return action in self.grants.get(agent, set())


class Approvals:
    """One person's yes to one proposal, for 15 minutes, once."""

    def __init__(self):
        self.rows = {}

    def grant(self, proposal, by, now):
        self.rows[digest(proposal)] = {"by": by, "until": now + 15, "used": False}

    def use(self, proposal, now):
        row = self.rows.get(digest(proposal))
        if not row:
            return "no approval for this proposal"
        if row["used"]:
            return "approval already used"
        if now > row["until"]:
            return "approval expired"
        row["used"] = True
        return "ok"


class Supplier:
    """The outside company. It keeps its own list of orders."""

    def __init__(self, price=12, down_for=0, lose_answer=False):
        self.price, self.down_for, self.lose_answer, self.orders = price, down_for, lose_answer, []

    def quote(self):
        if self.down_for > 0:
            self.down_for -= 1
            raise ConnectionError("supplier is down")
        return self.price

    def place(self, reference, lamps, price):
        self.orders.append((reference, lamps, price))
        if self.lose_answer:
            self.lose_answer = False
            raise TimeoutError("no answer")
        return f"PO-{len(self.orders)}"

    def find(self, reference):
        return next((f"PO-{i}" for i, order in enumerate(self.orders, 1) if order[0] == reference), None)
