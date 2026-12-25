"""Ask the model everything once per round and save its replies. score.py works from the saved file."""
import argparse
import json
import pathlib
import time

from langchain_ollama import ChatOllama

from agent import SORT, WRITE, Sorted, Sql
from questions import QUESTIONS


def saved(path):
    lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines() if pathlib.Path(path).exists() else []
    return [json.loads(line) for line in lines]


def main(name, rounds, out):
    done = {(row["round"], row["step"], row["question"]) for row in saved(out)}
    asked = [text for _, question, detail, _ in QUESTIONS for text in ([question, f"{question} ({detail})"] if detail else [question])]
    with open(out, "a", encoding="utf-8") as file:
        for round_ in range(1, rounds + 1):
            model = ChatOllama(model=name, temperature=0.2, seed=round_, reasoning=False, num_ctx=8192, num_predict=600)
            for step, schema, prompt in (("sort", Sorted, SORT), ("write", Sql, WRITE)):
                structured = model.with_structured_output(schema, method="json_schema", include_raw=True)
                for question in asked:
                    if (round_, step, question) in done:
                        continue
                    start = time.perf_counter()
                    parsed = structured.invoke([("system", prompt), ("human", question)])["parsed"]
                    row = dict(round=round_, step=step, question=question, reply=parsed.model_dump() if parsed else None, seconds=round(time.perf_counter() - start, 1))
                    file.write(json.dumps(row) + "\n")
                    file.flush()
                    print(round_, step, row["seconds"], question[:60], "|", str(row["reply"])[:160], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="shop-test")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--out", default="replies.jsonl")
    options = parser.parse_args()
    main(options.model, options.rounds, options.out)
