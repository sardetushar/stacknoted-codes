import json

catalogue = {"DOCK-01": 12900, "DOCK-02": 17900}


def inspect(raw, allowed, budget_cents, requested_sku, requested_quantity):
    try:
        proposal = json.loads(raw)
    except json.JSONDecodeError:
        return "invalid JSON"
    if type(proposal) is not dict or set(proposal) != {
        "sku", "quantity", "unit_price_cents", "currency"
    }:
        return "invalid shape"
    sku = proposal["sku"]
    quantity = proposal["quantity"]
    price = proposal["unit_price_cents"]
    if (
        type(sku) is not str
        or type(quantity) is not int or quantity < 1
        or type(price) is not int or price < 0
        or proposal["currency"] != "USD"
    ):
        return "invalid shape"
    if (sku, quantity) != (requested_sku, requested_quantity):
        return "request mismatch"
    if catalogue.get(sku) != price:
        return "catalogue mismatch"
    if not allowed or quantity * price > budget_cents:
        return "approval required"
    return "ready for review"


item = {"sku": "DOCK-01", "quantity": 2, "unit_price_cents": 12900,
        "currency": "USD"}
for label, draft, allowed, budget in (
    ("matching quote", item, True, 30000),
    ("wrong item", {**item, "sku": "DOCK-02", "unit_price_cents": 17900}, True, 40000),
    ("wrong price", {**item, "unit_price_cents": 9900}, True, 30000),
    ("wrong quantity type", {**item, "quantity": True}, True, 30000),
    ("no authority", item, False, 30000),
    ("over budget", item, True, 25000),
):
    result = inspect(json.dumps(draft), allowed, budget, "DOCK-01", 2)
    print(f"{label}: {result}")
