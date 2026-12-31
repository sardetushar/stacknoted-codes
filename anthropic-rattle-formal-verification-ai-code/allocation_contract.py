from z3 import And, If, Ints
from contract_lab import check_contract

def equal_weight_contracts():
    (total,) = Ints("total")
    pre = [total >= 0]
    fixed = ((total + 1) / 2, total / 2)
    unfair = (total, 0)
    def basic(pair):
        a, b = pair
        return And(a >= 0, b >= 0, a + b == total)
    def fair(pair):
        a, b = pair
        return And(basic(pair), a >= b, a - b <= 1)
    return {"unfair_conservation": check_contract(pre, basic(unfair), [total]),
            "unfair_balance": check_contract(pre, fair(unfair), [total]),
            "balanced": check_contract(pre, fair(fixed), [total])}

if __name__ == "__main__":
    results = equal_weight_contracts()
    for name, result in results.items(): print(name, result)
    assert results["unfair_conservation"][0] == "PROVED_IN_MODEL"
    assert results["unfair_balance"][0] == "COUNTEREXAMPLE"
    assert results["balanced"][0] == "PROVED_IN_MODEL"
