"""Count which exact facts survive repeated summaries by a real local model.

Needs Ollama with qwen3.5:4b. The chat is invented and its replies are fixed,
so the summary is the only thing the model writes. Results go to a JSON file.
"""
import argparse
import json
import re
import time

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain.agents.middleware.summarization import DEFAULT_SUMMARY_PROMPT
from langchain_core.messages import AIMessage, HumanMessage
from langchain_ollama import ChatOllama

from memory_lab import EchoModel

ROUND_1 = [
    ("Project code is ORION. We are moving the claims export to a new database.", "Noted."),
    ("The budget is $48,250 and the cutover is on 14 March.", "Recorded both."),
    ("The target runs PostgreSQL 16.4.", "I will check the syntax against that version."),
    ("Do not touch the billing_archive table. Legal has it on hold.", "Understood."),
    ("The source file is /srv/data/export_v2.csv.", "I can see the file."),
    ("We looked at a blue-green switch and rejected it because it doubles the hosting cost.",
     "Then I will plan a single cutover."),
    ("The cutover moved to 21 March. Ticket INC-20417 has the details.", "Date updated."),
    ("Set the import timeout to 45 seconds. Priya must sign off before we switch.",
     "Timeout set. I will ask Priya for the sign-off."),
]
ROUND_2 = [
    ("Run the import on the test copy.", "It finished without errors."),
    ("How do the row counts look?", "Source and target counts match."),
    ("Two claim dates look wrong.", "Both had a day and month swapped. I fixed the parser."),
    ("Add a check for that.", "Added a test for swapped dates."),
    ("Is the index build slow?", "It is the slowest step. I moved it after the load."),
    ("Good. Write the runbook outline.", "Outline written with load, index, verify and switch."),
]
ROUND_3 = [
    ("Add a rollback section.", "Added. It restores the old connection string."),
    ("Who reads the runbook?", "The on-call engineer on the night of the switch."),
    ("Make the steps shorter.", "Each step is now one line."),
    ("Did the nightly job pass?", "Yes, with the new date check."),
    ("Add a contact list.", "Added a contact section to the runbook."),
    ("What is left to do?", "A final rehearsal on the test copy."),
]
FACTS = {
    "project code": r"\bORION\b",
    "budget": r"48,?250",
    "new date": r"21(st)? (of )?March|March 21|03-21",
    "version": r"16\.4",
    "forbidden table": r"billing_archive",
    "file path": r"/srv/data/export_v2\.csv",
    "rejected option": r"(?i)blue[- ]green",
    "ticket": r"INC-20417",
    "timeout": r"(?i)45[- ]?s(ec)?",
    "approver": r"Priya",
}
KEEP_VALUES = """## EXACT VALUES

Copy every ID, amount, date, version, file path, limit, name and prohibition word for word, one per line. If the messages start with an earlier summary, carry over every value it lists. When a value changed, keep only the latest one.

"""
PROMPTS = {
    "default": DEFAULT_SUMMARY_PROMPT,
    "exact values": DEFAULT_SUMMARY_PROMPT.replace("## NEXT STEPS", KEEP_VALUES + "## NEXT STEPS"),
}


def as_messages(turns):
    return [m for user, reply in turns for m in (HumanMessage(user), AIMessage(reply))]


def score(summary):
    return [name for name, pattern in FACTS.items() if re.search(pattern, summary)]


def summarise(model, prompt, messages):
    """One pass through the real middleware. Returns the new message list."""
    agent = create_agent(EchoModel(), tools=[], middleware=[SummarizationMiddleware(
        model=model, trigger=("messages", 3), keep=("messages", 1), summary_prompt=prompt,
    )])
    # The last user message only triggers the call and is kept out of the summary.
    state = agent.invoke({"messages": [*messages, HumanMessage("Continue.")]})
    return state["messages"][0]


def chain(prompt_name, seed, model_name="qwen3.5:4b"):
    model = ChatOllama(model=model_name, seed=seed, temperature=0.7, num_ctx=8192,
                       num_predict=900, reasoning=False)
    messages, rows = [], []
    for number, turns in enumerate((ROUND_1, ROUND_2, ROUND_3), 1):
        started = time.time()
        summary = summarise(model, PROMPTS[prompt_name], [*messages, *as_messages(turns)])
        kept = score(summary.text)
        rows.append({"prompt": prompt_name, "seed": seed, "round": number, "kept": kept,
                     "lost": [f for f in FACTS if f not in kept],
                     "seconds": round(time.time() - started, 1), "summary": summary.text})
        print(prompt_name, seed, number, len(kept), rows[-1]["lost"], rows[-1]["seconds"], flush=True)
        messages = [summary]
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--prompts", nargs="+", default=list(PROMPTS))
    parser.add_argument("--out", default="compression_results.json")
    args = parser.parse_args()
    results = []
    for seed in range(args.first_seed, args.first_seed + args.seeds):
        for name in args.prompts:
            results += chain(name, seed)
            with open(args.out, "w", encoding="utf-8") as handle:
                json.dump(results, handle, indent=1)
