# Test whether your agent evals notice a missing control

Companion code for the StackNoted guide "Build an AI agent evaluation harness: tasks, graders and red-team cases".

`desk.py` is a refund agent with five controls. `cases.py` has eight cases, five of them adversarial. `evaluate.py` switches off one control at a time and shows which cases fail, with two kinds of grader.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python evaluate.py
python -m pytest -q
```

The model is a script with fixed words, so only the harness changes between runs.

Read the full guide: https://stacknoted.com/blog/ai-agent-evaluation-harness/
