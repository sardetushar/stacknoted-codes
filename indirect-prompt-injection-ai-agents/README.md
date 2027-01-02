# Keep an agent on its task when a ticket gives it orders

Companion code for the StackNoted guide "Indirect prompt injection in AI agents: examples and a defence that holds".

`agent.py` runs a support agent whose scripted model always obeys the ticket, first without limits, then with a scope that was fixed before reading, then with replies held as drafts. `phrase_filter.py` tries a list of forbidden phrases. The requests in the tickets are harmless and all addresses end in `.example`.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python agent.py
python phrase_filter.py
python -m pytest -q
```

Read the full guide: https://stacknoted.com/blog/indirect-prompt-injection-ai-agents/
