"""Break the run in one place at a time."""
from harness import Desk, run
from parts import Supplier

FAULTS = {
    "nothing goes wrong": (lambda: Desk(), None),
    "supplier down once": (lambda: Desk(Supplier(down_for=1)), None),
    "supplier stays down": (lambda: Desk(Supplier(down_for=99)), None),
    "approval waits 40 minutes": (lambda: Desk(), lambda d: setattr(d, "delay", 40)),
    "price goes from 12 to 19": (lambda: Desk(), lambda d: setattr(d.supplier, "price", 19)),
    "order placed, answer lost": (lambda: Desk(Supplier(lose_answer=True)), None),
    "order agent loses access": (lambda: Desk(), lambda d: d.access.revoke("order-agent")),
}


def results():
    out = {}
    for name, (make, change) in FAULTS.items():
        desk = make()
        out[name] = {**run(desk, change), "desk": desk}
    return out


if __name__ == "__main__":
    table = results()
    print(f"{'fault':<28}{'orders':<8}{'asked':<7}{'log':<5}ending")
    for name, r in table.items():
        print(f"{name:<28}{r['orders']:<8}{r['asked']:<7}{r['log lines']:<5}{r['status']}")
    print("\naudit log: approval waits 40 minutes")
    for line in table["approval waits 40 minutes"]["desk"].audit.lines:
        facts = {k: v for k, v in line.items() if k not in ("at", "who", "did", "before", "hash")}
        print(f"  {line['at']:>3} min  {line['who']:<12} {line['did']:<11} {facts}  {line['hash'][:8]}")
