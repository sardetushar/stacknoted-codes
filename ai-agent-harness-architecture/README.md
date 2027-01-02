# AI agent harness: remove one control at a time

Companion code for the StackNoted guide "What is an AI agent harness? Architecture, examples and a test you can run".

A scripted model replays four fixed behaviours against a synthetic change service. `harness.py` runs each one with the full harness, with one control removed, and with all three removed.

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python harness.py
python -m pytest -q
```

No API key, live model or real deployment service is used. The scripted mistakes are deliberate and do not measure how often a live model makes them.

Read the full guide: https://stacknoted.com/blog/ai-agent-harness-architecture/
