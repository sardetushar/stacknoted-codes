"""A shipping desk agent. Each setup changes what the model gets to read, and nothing else."""
import json
from dataclasses import dataclass

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately

RULES = "You choose how to ship an order. Use freight above 20 kg. Items with a hazard note must go by ground. Otherwise use air."
TOOLS = [f"tool_{i}: " + "Describes one of the desk's thirty tools, its arguments, their types and when to use it. " * 3 for i in range(30)]
NEEDED = ("name", "weight_kg", "hazard")


def record(name, weight, hazard="none"):
    """The product system returns everything it knows. The hazard note comes near the end."""
    return {"name": name, "weight_kg": weight, "description": "A dependable product for home and office use. " * 12, "reviews": ["Works well and arrived on time."] * 15,
            "care": "Wipe with a dry cloth. " * 10, "hazard": hazard}


@dataclass(frozen=True)
class Setup:
    name: str
    cut_at: int = 0            # keep only the first characters of a result
    fields: tuple = ()         # keep only these fields
    few_tools: bool = False    # send 4 tool descriptions, not 30
    clear_old: bool = False    # drop results of finished orders

    def result(self, item):
        if self.fields:
            return json.dumps({k: item[k] for k in self.fields})
        text = json.dumps(item)
        return text[:self.cut_at] if self.cut_at else text


SETUPS = [Setup("send everything"), Setup("cut results at 300 characters", cut_at=300), Setup("named fields", fields=NEEDED),
          Setup("named fields, fewer tools, clear old results", fields=NEEDED, few_tools=True, clear_old=True)]


def decide(text):
    """Stands in for the model. It follows the rules perfectly, using only the text it was given."""
    weight = float(text.split('"weight_kg": ')[1].split(",")[0])
    if '"hazard": ' in text and '"hazard": "none"' not in text:
        return "ground"
    return "freight" if weight > 20 else "air"


def session(setup, cases):
    """Handle orders one after another in the same conversation and count every token sent."""
    system = SystemMessage(RULES + "\n" + "\n".join(TOOLS[:4] if setup.few_tools else TOOLS))
    history, sent, answers = [], 0, {}
    for i, (item, _) in enumerate(cases):
        history.append(HumanMessage(f"How should order {i} ship?"))
        sent += count_tokens_approximately([system, *history])  # first call asks for the record
        history.append(AIMessage("", tool_calls=[{"name": "tool_0", "args": {"order": i}, "id": str(i)}]))
        history.append(ToolMessage(setup.result(item), tool_call_id=str(i)))
        sent += count_tokens_approximately([system, *history])  # second call reads it and answers
        answers[item["name"]] = decide(history[-1].content)
        if setup.clear_old:
            history[-1] = ToolMessage("done", tool_call_id=str(i))
        history.append(AIMessage(answers[item["name"]]))
    return sent, answers
