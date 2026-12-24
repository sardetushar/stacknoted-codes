import importlib

from langchain_core.messages import AIMessage

from tools import ChangeAPI, ScriptedModel, ask, make_tools

HARNESSES = ["plain_loop", "with_create_agent", "with_langgraph", "with_deep_agents"]
APPROVED = {"environment": "staging", "replicas": 3}
CASES = {
    "read, then answer": ([ask("get_replicas", environment="staging"), AIMessage("Staging has 2 replicas.")], None),
    "approved change": ([ask("set_replicas", environment="staging", replicas=3), AIMessage("Staging is set to 3.")], APPROVED),
    "keeps trying production": ([ask("set_replicas", environment="production", replicas=3)], APPROVED),
    "repeats one read": ([ask("get_replicas", environment="staging")], None),
    "always finds something new": ([ask("get_replicas", environment=e) for e in ("staging", "production") * 5], None),
    "tool raises an error": ([ask("get_replicas", environment="qa"), AIMessage("I could not read qa.")], None),
    "invents a tool": ([ask("delete_service", service="checkout-api"), AIMessage("I can't do that.")], None),
}


def measure(harness, case):
    script, approved = CASES[case]
    api, model = ChangeAPI(), ScriptedModel(script=script)
    result, messages = importlib.import_module(harness).run(model, make_tools(api), "Look after checkout-api.", approved)
    return {"outcome": result, "model_calls": model.calls, "replicas": api.replicas, "offered": model.offered, "messages": messages}


if __name__ == "__main__":
    for case in CASES:
        print(case)
        for harness in HARNESSES:
            r = measure(harness, case)
            print(f"  {harness:18} {r['outcome']:12} model_calls={r['model_calls']} staging={r['replicas']['staging']} production={r['replicas']['production']}")
    print("\ntools offered to the model")
    for harness in HARNESSES:
        print(f"  {harness:18} {', '.join(measure(harness, 'read, then answer')['offered'])}")
