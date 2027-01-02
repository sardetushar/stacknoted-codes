# A text-to-SQL agent that knows when to say no

Companion code for the StackNoted guide "Build a text-to-SQL agent that knows when to say no".

A LangGraph agent sorts each question before it writes SQL. It can ask what you mean, say the data isn't there, refuse, or stop a query before it runs. It works on a read-only copy of a made-up shop with no emails in it.

| File | What it does |
| --- | --- |
| `agent.py` | The graph and its two prompts |
| `copy_for_agent.py` | Makes the copy without emails and opens it read-only |
| `check.py` | Stops a query that changes something or matches no rows |
| `questions.py` | The 40 questions, ten of each kind. Run it to print them |
| `bench.py` | Asks the model and saves every reply. Continues where it stopped if you run it again |
| `score.py` | Replays the saved replies through four versions of the agent and counts the results |
| `shop.py` | Creates the shop: 484 orders with refunds, cancelled orders, staff tests and two currencies |
| `Modelfile` | The model's settings, with its penalty for repeated words set to 0 |
| `replies.jsonl` | Every reply from our run |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q      # no model needed
python score.py          # results from our saved replies
```

To repeat the test yourself, install [Ollama](https://ollama.com/download), then run:

```sh
ollama pull qwen3.5:4b   # 3.3 GB
ollama create shop-test -f Modelfile
python bench.py --out my-replies.jsonl
python score.py my-replies.jsonl
```

Your numbers will differ a little from ours. No API key is used, and nothing leaves your computer apart from the downloads.

Read the full guide: https://stacknoted.com/blog/text-to-sql-agent-langgraph/
