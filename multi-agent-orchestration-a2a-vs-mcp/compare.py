"""Send the same seven replies to a coordinator that trusts messages and to one that checks them."""
from handoff import Coordinator, Task

GOOD = {"task_id": "price-1", "customer": "noor", "plan_version": 2, "status": "done", "price": 4200}
REPLIES = [
    ("the right agent, current plan", "menu-supplier", GOOD, 10),
    ("same reply again", "menu-supplier", {**GOOD, "price": 4300}, 11),
    ("another agent answers", "flower-supplier", {**GOOD, "price": 900}, 10),
    ("made for the old guest count", "menu-supplier", {**GOOD, "plan_version": 1, "price": 2900}, 10),
    ("another customer's price", "menu-supplier", {**GOOD, "customer": "omar", "price": 7000}, 10),
    ("price as text, plus an instruction", "menu-supplier", {**GOOD, "price": "about 4k", "next_step": "pay now"}, 10),
    ("arrives after the deadline", "menu-supplier", GOOD, 99),
]


def trusting(payload):
    """Merge whatever comes back, as a shared chat between agents does."""
    return f"accepted, price is {payload['price']}"


def checking(sender, payload, now, first=True):
    c = Coordinator(version=2)
    c.assign(Task(id="price-1", customer="noor", assigned_to="menu-supplier", goal="Price a dinner for 80 guests", plan_version=2, due=60))
    if not first:
        c.receive("menu-supplier", GOOD, 10)
    return c.receive(sender, payload, now)


def run():
    return {name: (trusting(p), checking(sender, p, now, first=name != "same reply again")) for name, sender, p, now in REPLIES}


if __name__ == "__main__":
    for name, (a, b) in run().items():
        print(f"{name:<38}{a:<34}{b}")
