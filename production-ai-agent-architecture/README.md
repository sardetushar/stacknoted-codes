# A complete multi-agent harness, broken in six places

Companion code for the StackNoted guide "AI agent architecture for production: a complete multi-agent harness".

`parts.py` has the audit log, access list, approvals and supplier. `harness.py` connects them in a LangGraph workflow with two fact-finding agents, a person and an ordering agent. `faults.py` breaks the run in one place at a time.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python faults.py
python -m pytest -q
```

The agents are plain functions so the result is the same each time. Nothing is sent over a network.

Read the full guide: https://stacknoted.com/blog/production-ai-agent-architecture/
