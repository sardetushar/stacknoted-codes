"""Time the first token of a local model with a cold, repeated and changed prompt. Every row is saved."""
import argparse
import json
import time
import urllib.request
from pathlib import Path

URL = "http://127.0.0.1:11434/api/chat"
QUESTIONS = ("How long do I have to return item type 3?", "Can I still return item type 9 after two weeks?", "Which item type has the longest limit?")


def manual(rules, version):
    """A made-up returns manual. The version comes first, so a new version shares nothing with the old one."""
    lines = [f"Rule {n}: item type {n} can be returned within {10 + n} days if the box is closed." for n in range(1, rules + 1)]
    return f"Version {version} of the returns manual.\n" + "\n".join(lines)


def messages(system, question):
    return [{"role": "system", "content": system}, {"role": "user", "content": question}]


def ask(model, chat, batch=512, answer=24):
    """Send one request and return the wait for the first token with the counts the server reports."""
    body = dict(model=model, messages=chat, stream=True, think=False, keep_alive="10m",
                options=dict(temperature=0, seed=1, num_ctx=4096, num_predict=answer, num_batch=batch))
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    start, first = time.perf_counter(), None
    with urllib.request.urlopen(request, timeout=300) as reply:
        for line in reply:
            chunk = json.loads(line)
            if first is None and (chunk["message"]["content"] or chunk["done"]):
                first = time.perf_counter() - start
    return dict(first_token=round(first, 2), prompt=chunk["prompt_eval_count"], cached=chunk.get("prompt_eval_cached_count", 0),
                prefill=round(chunk["prompt_eval_duration"] / 1e9, 2), tokens_per_second=round(chunk["eval_count"] / (chunk["eval_duration"] / 1e9), 1))


def plan(rules, round_, batch):
    """The requests of one round in order. Each one can only reuse what an earlier one left behind."""
    version = f"{round_}.{batch}.{rules}"
    guide, other = manual(rules, version), manual(rules, "other " + version)
    one, two, three = QUESTIONS
    yield "first time", messages(guide, one)
    yield "same request again", messages(guide, one)
    yield "new question", messages(guide, two)
    if batch == 512:
        yield "date on top", messages(f"Today is {round_} December 2026.\n{guide}", three)
        yield "date at the end", messages(guide, f"{three} Today is {round_} December 2026.")
        yield "other manual", messages(other, one)
        yield "back to the first manual", messages(guide, three)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--model", default="shop-test")
    args.add_argument("--rounds", type=int, default=3)
    args.add_argument("--out", default="timings.jsonl")
    args = args.parse_args()
    out = Path(args.out)
    done = {(r["rules"], r["batch"], r["round"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
    for batch, sizes in ((512, (30, 80)), (128, (80,))):
        ask(args.model, messages("Warm up.", "Hello"), batch, answer=1)  # Loads the model, so that loading isn't part of a timing.
        for round_ in range(1, args.rounds + 1):
            for rules in sizes:
                if (rules, batch, round_) in done:
                    continue
                rows = [dict(rules=rules, batch=batch, round=round_, request=name, **ask(args.model, chat, batch)) for name, chat in plan(rules, round_, batch)]
                with out.open("a", encoding="utf-8") as file:  # A round is saved whole, because each request depends on the ones before it.
                    file.writelines(json.dumps(row) + "\n" for row in rows)
                for row in rows:
                    print(*row.values(), flush=True)
