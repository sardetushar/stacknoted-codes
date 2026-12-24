# Stop, continue and limit a long-running agent

Companion code for the StackNoted guide "Long-running AI agents: pause, resume and stay within budget".

`limits.py` measures LangChain's call limits across restarts and counts the requests that stacked retries send during an outage. `job.py` stops a night job in the middle of a write and continues it.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python limits.py
python job.py
python -m pytest -q
```

The model is a script and the shop is a Python class. Nothing is sent over a network.
