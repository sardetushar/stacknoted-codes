"""Send the same requests to a local model in five ways and save every reply."""
import argparse
import json
import time
from pathlib import Path

from langchain_ollama import ChatOllama

from quote import RULES, Choice, Quote, QuoteOrNot, shape
from purchases import REQUESTS

WAYS = {  # name -> the schema named in the prompt, and what the server is told to enforce
    "prompt only": (Quote, None),
    "JSON mode": (Quote, "json"),
    "schema": (Quote, Quote.model_json_schema()),
    "schema with a way out": (QuoteOrNot, QuoteOrNot.model_json_schema()),
    "pick from a list": (Choice, Choice.model_json_schema()),
}


def main(model, rounds, out):
    done = {(r["round"], r["way"], r["request"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
    for round_ in range(1, rounds + 1):
        for way, (schema, enforced) in WAYS.items():
            llm = ChatOllama(model=model, temperature=0.2, seed=round_, reasoning=False, num_ctx=4096, num_predict=200, format=enforced)
            for kind, request, _ in REQUESTS:
                if (round_, way, request) in done:
                    continue
                start = time.perf_counter()
                reply = llm.invoke([("system", RULES + shape(schema)), ("human", request)])
                row = dict(round=round_, way=way, kind=kind, request=request, text=reply.content, stopped=reply.response_metadata["done_reason"], seconds=round(time.perf_counter() - start, 1))
                with out.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row) + "\n")
                print(round_, row["seconds"], way, "|", request, "|", " ".join(reply.content.split())[:170], flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--model", default="quote-test")
    args.add_argument("--rounds", type=int, default=3)
    args.add_argument("--out", type=Path, default=Path("replies.jsonl"))
    args = args.parse_args()
    main(args.model, args.rounds, args.out)
