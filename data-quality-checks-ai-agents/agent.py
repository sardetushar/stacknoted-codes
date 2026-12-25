"""An agent whose only tool returns a number together with what the checks say about it."""
from typing import Literal

from langchain.agents import create_agent
from langchain.tools import tool

from answer import Question, decide, matters, number
from checks import failures

PROMPT = """Today is 12 December 2026. You answer questions about an online shop with the shop_number tool.
Reply in one or two short sentences. If the tool gives a warning, pass it on. If the tool gives no number, say why and don't guess one."""


def number_tool(con):
    failed = failures(con)  # Once for each load, not once for each question.

    @tool(response_format="content_and_artifact")
    def shop_number(
        metric: Literal["revenue", "orders", "refunds", "average order", "cancelled orders", "largest payment"],
        months: list[Literal["2026-10", "2026-11", "2026-12"]],
        shop: Literal["all", "London", "Berlin"] = "all",
    ):
        """Get one of the shop's agreed numbers. Money is in pounds."""
        question = Question(metric, tuple(months), shop)
        state = decide(question, failed)
        reasons = [c.says for c, places in failed if state == "note" or matters(question, c, places)]
        if state == "stop":
            return f"No number. A data check failed: {'; '.join(reasons)}.", dict(state=state, reasons=reasons)
        value = number(con, question)
        text = f"{metric} for {', '.join(months)}, {shop} shops: {value:,.2f}."
        if state == "note":
            text += f" Warning: a data check failed ({'; '.join(reasons)}). It doesn't affect this number."
        return text, dict(state=state, reasons=reasons, value=value)

    return shop_number


def ask(model, con, question):
    """The model's words, and the facts from the tool. Show both to the user: the model may leave something out."""
    agent = create_agent(model, [number_tool(con)], system_prompt=PROMPT)
    messages = agent.invoke({"messages": [("human", question)]})["messages"]
    return messages[-1].text, [m.artifact for m in messages if m.type == "tool" and m.artifact]
