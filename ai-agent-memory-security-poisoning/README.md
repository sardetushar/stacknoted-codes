# Stop a false memory, and remove it completely

Companion code for the StackNoted guide "AI agent memory security: stop a poisoned memory from coming back".

`memory.py` adds a source, a parent list and a waiting state to a LangGraph store. `sessions.py` plants a false rule and cleans it up. `agent.py` shows a LangChain tool where the application, and not the model, records the source.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`. The embedding is a word count, so no model is needed.

```sh
python -m pip install -r requirements.txt
python sessions.py
python agent.py
python -m pytest -q
```

Read the full guide: https://stacknoted.com/blog/ai-agent-memory-security-poisoning/
