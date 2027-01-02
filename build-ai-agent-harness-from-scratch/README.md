# Build an AI agent harness from scratch

Companion code for the StackNoted guide "Build an AI agent harness from scratch with LangChain and LangGraph".

`policy.py` holds the rules. `plain_loop.py`, `with_create_agent.py`, `with_langgraph.py` and `with_deep_agents.py` run them. `subagent_check.py` shows that a guard on the main agent does not cover a Deep Agents subagent.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python compare.py
python subagent_check.py
python -m pytest -q
```

The model is scripted. No API key or real service is used.

Read the full guide: https://stacknoted.com/blog/build-ai-agent-harness-from-scratch/
