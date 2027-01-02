# Semantic layer vs text-to-SQL: the same questions, both ways

Companion code for the StackNoted guide "Semantic layer vs text-to-SQL: the same questions, both ways".

One small local model answers 18 questions about a made-up online shop. It does this in three ways: writing SQL from the tables alone, writing SQL with the shop's rules in the prompt, and choosing a metric from a dbt semantic layer. Every reply is saved and scored against answers worked out in plain Python.

| File | What it does |
| --- | --- |
| `shop.py` | Creates the shop: 484 orders with refunds, cancelled orders, staff tests and two currencies |
| `questions.py` | The 18 questions and their right answers. Run it to print them |
| `dbt/` | Four metrics as a dbt project |
| `routes.py` | The three routes, their prompts and the one retry after an error |
| `score.py` | Right, wrong, declined or failed |
| `bench.py` | Asks the model and saves every reply. Continues where it stopped if you run it again |
| `report.py` | Turns the saved replies into tables |
| `refusals.py` | Runs the forms the model refused, to see what the refusals cost |
| `Modelfile` | The model's settings, with its penalty for repeated words set to 0 |
| `results.jsonl` | Every reply from our run |
| `results-judge-first.jsonl` | The semantic layer route again, with `can_answer` as the first field |

Tested with Python 3.14.7. dbt-metricflow 0.16.0 needs a Python version below 3.15. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q      # about 90 seconds, no model needed
python report.py         # tables from our saved replies
python refusals.py       # about a minute
```

To repeat the test yourself, install [Ollama](https://ollama.com/download), then run:

```sh
ollama pull qwen3.5:4b   # 3.3 GB
ollama create shop-test -f Modelfile
python bench.py --out my-results.jsonl
python report.py my-results.jsonl
```

On a laptop processor without a usable graphics card, the full run took us well over an hour. `bench.py` continues where it stopped, and `--runs 1` gives a quick look. Your numbers will differ a little from ours. No API key or dbt account is used, and nothing leaves your computer apart from the downloads.

The generated SQL runs against a throwaway in-memory database, and only a single SELECT is accepted. Don't point `routes.py` at a database you care about.

Read the full guide: https://stacknoted.com/blog/semantic-layer-vs-text-to-sql/
