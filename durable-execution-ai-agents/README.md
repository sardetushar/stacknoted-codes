# Recover an agent without paying twice

Companion code for the StackNoted guide "Durable execution for AI agents: recover without repeating the action".

`experiment.py` starts a LangGraph worker in its own process, kills it before or after a payment, starts a second worker and counts the payments. `bank.py` is a pretend payment provider that remembers a key for 24 hours.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python experiment.py
python -m pytest -q
```

Each run takes about 15 seconds because it starts 24 worker processes. No real payment service is used.

Read the full guide: https://stacknoted.com/blog/durable-execution-ai-agents/
