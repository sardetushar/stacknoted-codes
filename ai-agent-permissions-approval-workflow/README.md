# AI agent approvals that cover one action, once

Companion code for the StackNoted guide "AI agent permissions and human approval: a workflow that cannot be reused".

`approvals.py` stores approvals, `service.py` checks them, and `agent.py` compares a plain pause with a bound approval using LangChain's human-in-the-loop middleware and a scripted model.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python agent.py
python -m pytest -q
```

No API key or real service is used.

Read the full guide: https://stacknoted.com/blog/ai-agent-permissions-approval-workflow/
