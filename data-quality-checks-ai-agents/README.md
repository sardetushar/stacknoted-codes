# Data quality checks for AI agents: when should it refuse to answer?

Companion code for the StackNoted guide "Data quality checks for AI agents: when should it refuse to answer?".

A made-up shop's data is damaged in ten ways. Nine checks run on each version. Fifteen questions are then answered under three rules for what a failed check should do.

| File | What it does |
| --- | --- |
| `faults.py` | The ten kinds of damage |
| `checks.py` | The checks. Each one returns the month and shop of the problem |
| `answer.py` | Works out a number and decides whether a failed check matters for it |
| `compare.py` | Compares the three rules and prints the results |
| `agent.py`, `bench.py` | A LangChain agent whose tool passes the warning on, and the questions we asked it |
| `shop.py` | Creates the shop: 484 orders with refunds, cancelled orders, staff tests and two currencies |
| `Modelfile` | The model's settings, with its penalty for repeated words set to 0 |
| `replies.jsonl` | Every reply from our run |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python compare.py
python -m pytest -q
```

To ask the model yourself, install [Ollama](https://ollama.com/download), then run:

```sh
ollama pull qwen3.5:4b   # 3.3 GB
ollama create shop-test -f Modelfile
python bench.py my-replies.jsonl
```

No API key is used, and nothing leaves your computer apart from the downloads.

Read the full guide: https://stacknoted.com/blog/data-quality-checks-ai-agents/
