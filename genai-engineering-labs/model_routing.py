# (case, permission, known complex, gold, small response, validator passes)
cases = [
    ("order status", True, False, "shipped", "shipped", True),
    ("unknown code", True, False, "manual", "made_up", False),
    ("regional rule", True, False, "15 days", "30 days", True),
    ("split shipment", True, True, "two parcels", "one parcel", True),
    ("restricted case", False, False, None, None, False),
]


def run(policy, row):
    name, allowed, complex_case, gold, small_answer, passes = row
    if not allowed:
        return name, None, 0, 0, "review"
    if policy == "large" or (policy == "route" and complex_case):
        return name, True, 5, 400, "large"
    if policy == "route" and not passes:
        return name, True, 6, 520, "small + large"
    return name, small_answer == gold, 1, 120, "small"


for policy in ("small", "large", "route"):
    results = [run(policy, c) for c in cases]
    correct = sum(correct is True for _, correct, *_ in results)
    cost = sum(cost for _, _, cost, *_ in results)
    worst = max(ms for _, _, _, ms, _ in results)
    print(f"{policy}: {correct}/4 correct, cost {cost}, worst {worst} ms")


for name, correct, _, _, route in [run("route", c) for c in cases]:
    status = "review" if correct is None else "correct" if correct else "wrong"
    print(f"{name}: {route} -> {status}")
