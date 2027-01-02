# Give an AI agent its own identity and a smaller token

Companion code for the StackNoted guide "AI agent authentication and authorization: from OAuth to workload identity".

`tokens.py` is a local token service that follows the shape of OAuth token exchange. `compare.py` runs the same steps with a person's own token and with a delegated one. `agent.py` shows a LangChain tool that fetches its token without showing it to the model.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python compare.py
python agent.py
python -m pytest -q
```

The token service is for learning. Use your identity provider in production. No real account or service is contacted.

Read the full guide: https://stacknoted.com/blog/ai-agent-authentication-authorization/
