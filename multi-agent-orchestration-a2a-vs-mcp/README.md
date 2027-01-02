# Hand work to another agent and check what comes back

Companion code for the StackNoted guide "Multi-agent orchestration patterns, and when you need A2A or MCP".

`handoff.py` has a typed task, a typed result and the coordinator's checks. `compare.py` sends seven replies to a coordinator that trusts them and one that checks them. `flow.py` sends two tasks out in parallel with LangGraph.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python compare.py
python flow.py
python -m pytest -q
```

The workers are plain functions, so no model, A2A server or MCP server is needed.

Read the full guide: https://stacknoted.com/blog/multi-agent-orchestration-a2a-vs-mcp/
