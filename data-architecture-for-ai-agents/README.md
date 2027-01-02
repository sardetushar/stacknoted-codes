# Data architecture for AI agents: the full build, from feed to answer

Companion code for the StackNoted guide "Data architecture for AI agents: the full build, from feed to answer".

Two made-up shops send a file every night. A small AI agent answers questions about revenue, orders and the average order. Six faults are tried on the whole build, and again with one part taken away at a time.

| File | What it does |
| --- | --- |
| `feed.py` | Writes the nightly files, with or without a fault |
| `load.py` | Checks the shape of each file, loads both into one table and checks the rows |
| `metrics.py` | The three numbers, each defined once, and the receipt saved with every answer |
| `agent.py` | The model reads the question. Code checks access and failed checks, runs the query and writes the reply |
| `situations.py` | Runs all the faults and shows what the user is told |
| `trace.py` | Goes from a receipt back to the lines in the files, and times each step |
| `bench.py` | Asks the real model to read ten questions, three times each |
| `replies.jsonl`, `Modelfile` | The model's replies from our run, and its settings |
| `shop.py` | Creates the made-up orders |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python situations.py
python trace.py
python -m pytest -q
```

To ask the model yourself, install [Ollama](https://ollama.com/download), then run:

```sh
ollama pull qwen3.5:4b   # 3.3 GB
ollama create shop-test -f Modelfile
python bench.py my-replies.jsonl
```

No API key is used, and nothing leaves your computer apart from the downloads.

Read the full guide: https://stacknoted.com/blog/data-architecture-for-ai-agents/
