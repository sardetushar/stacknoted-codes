# AI-ready data: one question, eight answers

Companion code for the StackNoted guide "AI-ready data: what an agent needs before it can answer".

A made-up online shop with six orders is asked "What was our revenue in November?" eight times: seven different queries, and the right one again after a file went missing. A small check then lists what an agent would have to guess, and a LangChain tool refuses to answer while anything is missing.

| File | What it does |
| --- | --- |
| `shop.py` | Creates the six orders in an in-memory DuckDB database |
| `november.py` | Asks the question eight times, then changes only the connection's time zone |
| `shop.yml` | The rules people at the shop already know |
| `ready.py` | Compares the rules with the tables and prints the gaps |
| `tools.py` | The usual schema lookup, a described version, and the revenue tool |
| `output.txt` | Output from our run |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python november.py
python ready.py --nothing-written
python ready.py
python ready.py --late
python tools.py
python -m pytest -q
```

`ready.py` ends with exit code 1 when it finds a gap, so a scheduled job can stop on it.

No API key or live model is used. The wrong queries are written by hand and don't measure how often a model would write them. The check knows whether a rule is written down, not whether it is right.

Read the full guide: https://stacknoted.com/blog/ai-ready-data-for-ai-agents/
