BLOCK = 2
cache = set()


def prefill(worker, tenant, model, tokens):
    """Count reused full blocks in one simulated cache namespace."""
    full_lengths = range(BLOCK, len(tokens) + 1, BLOCK)
    keys = [
        (worker, tenant, model, tokens[:length])
        for length in full_lengths
    ]
    reused = 0
    for key in keys:
        if key not in cache:
            break
        reused += BLOCK
    cache.update(keys)
    return reused, len(tokens) - reused


stable = ("product", "guide", "revision", "4", "answer", "briefly")
for label, worker, tenant, model, tokens in [
    ("cold", "A", "shop-1", "v1", stable + ("return", "policy")),
    ("warm", "A", "shop-1", "v1", stable + ("shipping", "rules")),
    ("changed early", "A", "shop-1", "v1",
     ("product", "guide", "revision", "5", "answer", "briefly", "shipping", "rules")),
    ("different worker", "B", "shop-1", "v1", stable + ("shipping", "rules")),
    ("different tenant", "A", "shop-2", "v1", stable + ("shipping", "rules")),
]:
    reused, computed = prefill(worker, tenant, model, tokens)
    print(f"{label}: reused {reused}, prefill {computed}")
