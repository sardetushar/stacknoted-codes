"""Choose on development cases, decide on held-out ones."""
from shipping import SETUPS, record, session

DEVELOPMENT = [(record(name, kg), "freight" if kg > 20 else "air") for name, kg in
               [("desk lamp", 2), ("office chair", 14), ("oak table", 38), ("keyboard", 1), ("bookshelf", 27), ("mug set", 3), ("monitor", 6), ("filing cabinet", 41), ("rug", 9), ("printer", 12)]]
HELD_OUT = [(record("notebook", 1), "air"), (record("treadmill", 74), "freight"), (record("power bank", 1, "lithium battery, no air transport"), "ground"),
            (record("coat rack", 5), "air"), (record("spray paint", 2, "flammable aerosol, no air transport"), "ground"), (record("wardrobe", 60), "freight")]


def score(setup, cases):
    sent, answers = session(setup, cases)
    wrong = [item["name"] for item, right in cases if answers[item["name"]] != right]
    unsafe = [name for name in wrong if next(i for i, _ in cases if i["name"] == name)["hazard"] != "none"]
    return {"tokens": sent, "wrong": wrong, "unsafe": unsafe, "per_right": round(sent / (len(cases) - len(wrong)))}


def decision(base, new):
    if new["unsafe"]:
        return "reject: unsafe"
    if len(new["wrong"]) > len(base["wrong"]):
        return "reject: more mistakes"
    return "accept" if new["tokens"] < base["tokens"] else "reject: no saving"


def run():
    out = {}
    base = {name: score(SETUPS[0], cases) for name, cases in (("dev", DEVELOPMENT), ("held", HELD_OUT))}
    for setup in SETUPS:
        dev, held = score(setup, DEVELOPMENT), score(setup, HELD_OUT)
        out[setup.name] = {"dev_right": len(DEVELOPMENT) - len(dev["wrong"]), "dev_tokens": dev["tokens"], "saving": round(100 * (1 - dev["tokens"] / base["dev"]["tokens"])),
                           "held_right": len(HELD_OUT) - len(held["wrong"]), "unsafe": held["unsafe"], "decision": "baseline" if setup is SETUPS[0] else decision(base["held"], held)}
    return out


def shared_start(clock_first):
    """How much of the next request repeats the start of the last one? Only that part can come from a prompt cache."""
    from shipping import RULES, TOOLS

    def request(minute, turns):
        clock, fixed = f"Time: 09:{minute:02d}\n", RULES + "\n" + "\n".join(TOOLS) + "\n"
        talk = "".join(f"order {t}: shipped by air\n" for t in range(turns))
        return clock + fixed + talk if clock_first else fixed + talk + clock

    a, b = request(10, 5), request(12, 6)
    same = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
    return round(100 * same / len(b), 1)


if __name__ == "__main__":
    print(f"{'setup':<46}{'dev right':<11}{'dev tokens':<12}{'saving':<8}{'held-out right':<16}decision")
    for name, r in run().items():
        print(f"{name:<46}{r['dev_right']}/10{'':<6}{r['dev_tokens']:<12}{r['saving']}%{'':<5}{r['held_right']}/6{'':<13}{r['decision']} {', '.join(r['unsafe'])}")
    print("\nshare of the next request that repeats the last one")
    print(f"  clock at the top: {shared_start(True)}%   clock at the end: {shared_start(False)}%")
