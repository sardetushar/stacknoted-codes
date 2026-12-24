"""Give an agent Ana's own token, then a delegated one, and try the same six things."""
import time

from tokens import AGENT, HELPER, ORDERS, REFUNDS, Issuer, Refused, Service


def attempt(action):
    try:
        return action()
    except Refused as error:
        return f"REFUSED: {error}"


def shared():
    """One token for everything, copied into the agent. It lists both APIs as its audience."""
    issuer = Issuer()
    orders, refunds = Service(issuer.public, ORDERS), Service(issuer.public, REFUNDS)
    token = issuer.sign_in("ana", [ORDERS, REFUNDS], "orders:read refunds:write")
    issuer.clock = lambda: time.time() - 600
    old = issuer.sign_in("ana", [ORDERS, REFUNDS], "orders:read refunds:write")
    return {
        "read order 1042": attempt(lambda: orders.call(token, "read 1042", "orders:read")),
        "refund order 1042": attempt(lambda: refunds.call(token, "refund 1042", "refunds:write")),
        "use it 10 minutes later": attempt(lambda: orders.call(old, "read 1042", "orders:read")),
        "log entry": orders.log[0],
    }


def delegated():
    issuer = Issuer()
    orders, refunds = Service(issuer.public, ORDERS), Service(issuer.public, REFUNDS)
    session = issuer.sign_in("ana", AGENT, "orders:read refunds:write")
    token = issuer.exchange(session, issuer.workload(AGENT), ORDERS, "orders:read")
    note = issuer.exchange(session, issuer.workload(AGENT), HELPER, "orders:read")
    child = issuer.exchange(note, issuer.workload(HELPER), ORDERS, "orders:read")
    result = {
        "read order 1042": attempt(lambda: orders.call(token, "read 1042", "orders:read")),
        "refund order 1042": attempt(lambda: refunds.call(token, "refund 1042", "refunds:write")),
        "order token, refund permission": attempt(lambda: orders.call(token, "refund 1042", "refunds:write")),
        "helper reads": attempt(lambda: orders.call(child, "read 1042", "orders:read")),
        "helper asks to refund": attempt(lambda: issuer.exchange(note, issuer.workload(HELPER), REFUNDS, "refunds:write")),
        "helper uses Ana's session": attempt(lambda: issuer.exchange(session, issuer.workload(HELPER), ORDERS, "orders:read")),
    }
    clock, issuer.clock = issuer.clock, lambda: time.time() - 600
    old = issuer.sign(300, sub="ana", act={"sub": AGENT}, aud=ORDERS, scope="orders:read")
    issuer.clock = clock
    result["use it 10 minutes later"] = attempt(lambda: orders.call(old, "read 1042", "orders:read"))
    ready = issuer.workload(AGENT)
    del issuer.agents[AGENT]
    result["new token after the agent is removed"] = attempt(lambda: issuer.exchange(session, ready, ORDERS, "orders:read"))
    result["old token after the agent is removed"] = attempt(lambda: orders.call(token, "read 1042", "orders:read"))
    result["log entries"] = "; ".join(orders.log[:2])
    return result


if __name__ == "__main__":
    for name, run in (("Ana's own token", shared), ("Delegated token", delegated)):
        print(name)
        for step, answer in run().items():
            print(f"  {step:<38} {answer}")
