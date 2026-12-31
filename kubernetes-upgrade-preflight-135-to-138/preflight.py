def gate(current, target, addons_checked, pdb, pods_on_node):
    """Decide whether to rehearse one node. Versions are minor numbers."""
    if type(current) is not int or type(target) is not int:
        return "HOLD: record both API server minor versions"
    if target != current + 1:
        return "HOLD: plan one minor upgrade at a time"
    if addons_checked is not True:
        return "HOLD: verify add-ons for this hop"
    if type(pods_on_node) is not int or pods_on_node != 1:
        return "HOLD: inspect which protected pods the node would lose"

    status = pdb.get("status", {})
    generation = pdb.get("metadata", {}).get("generation")
    observed = status.get("observedGeneration")
    allowed = status.get("disruptionsAllowed")
    if not (
        type(generation) is int and generation > 0
        and type(observed) is int and observed == generation
        and type(allowed) is int and allowed >= 0
    ):
        return "HOLD: collect current disruption budget status"
    if allowed == 0:
        return "HOLD: disruption budget allows zero evictions"
    return "REHEARSE: one candidate node with the approved runbook"


def budget(allowed, observed=3):
    return {
        "metadata": {"generation": 3},
        "status": {
            "observedGeneration": observed,
            "disruptionsAllowed": allowed,
        },
    }


cases = [
    ("skip-minors", 35, 38, True, budget(1), 1),
    ("unknown-add-ons", 35, 36, False, budget(1), 1),
    ("no-disruption-room", 35, 36, True, budget(0), 1),
    ("stale-budget", 35, 36, True, budget(1, observed=2), 1),
    ("two-protected-pods", 35, 36, True, budget(1), 2),
    ("canary", 35, 36, True, budget(1), 1),
]
for name, *inputs in cases:
    print(f"{name}: {gate(*inputs)}")
