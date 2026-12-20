"""Symbolic contract examples inspired by Rattle's verification goals.

These examples model selected expressions in Z3, not Rattle or machine code.
"""
from z3 import And, BitVecs, BitVecVal, If, Ints, Not, Or, Solver, ULE, ZeroExt, sat, unsat


def check_contract(preconditions, postcondition, inputs):
    solver = Solver()
    solver.add(*preconditions)
    feasible = solver.check()
    if feasible == unsat:
        return "INCONSISTENT_PRECONDITION", {}
    if feasible != sat:
        return "UNKNOWN", {}

    # A violation is an input for which P holds and Q is false.
    solver.add(Not(postcondition))
    result = solver.check()
    if result == unsat:
        return "PROVED_IN_MODEL", {}
    if result == sat:
        model = solver.model()
        witness = {str(value): model.eval(value, model_completion=True).as_long()
                   for value in inputs}
        return "COUNTEREXAMPLE", witness
    return "UNKNOWN", {}


def quota_cases():
    requested, capacity = Ints("requested capacity")
    pre = [requested >= 0, capacity >= 0]
    wrong = 0
    fixed = If(requested <= capacity, requested, capacity)

    def weak(out):
        return And(out >= 0, out <= capacity)

    def strong(out):
        return And(weak(out), out <= requested,
                   Or(out == requested, out == capacity))

    inputs = [requested, capacity]
    return {
        "quota/weak": check_contract(pre, weak(wrong), inputs),
        "quota/strong": check_contract(pre, strong(wrong), inputs),
        "quota/fixed": check_contract(pre, strong(fixed), inputs),
    }


def bounds_cases():
    length, start, offset = Ints("length start offset")
    common = [length > 0, start >= 0, start <= length, offset >= 0]
    index = start + offset
    valid_index = And(index >= 0, index < length)
    inputs = [length, start, offset]
    return {
        "bounds/inclusive": check_contract(
            common + [offset <= length - start], valid_index, inputs),
        "bounds/exclusive": check_contract(
            common + [offset < length - start], valid_index, inputs),
    }


def overflow_cases():
    left, right = BitVecs("left right", 8)
    exact = ZeroExt(1, left) + ZeroExt(1, right)
    wrapped = left + right
    same_sum = ZeroExt(1, wrapped) == exact
    inputs = [left, right]
    return {
        "overflow/unchecked": check_contract([], same_sum, inputs),
        "overflow/guarded": check_contract(
            [ULE(exact, BitVecVal(255, 9))], same_sum, inputs),
        "overflow/250+10": check_contract(
            [left == 250, right == 10], same_sum, inputs),
    }


def inconsistent_case():
    (x,) = Ints("x")
    return check_contract([x >= 0, x < 0], x == 42, [x])


def run_examples():
    return {
        **quota_cases(),
        **bounds_cases(),
        **overflow_cases(),
        "vacuity/contradiction": inconsistent_case(),
    }


if __name__ == "__main__":
    for name, (status, witness) in run_examples().items():
        print(f"{name}: {status}" + (f" {witness}" if witness else ""))
