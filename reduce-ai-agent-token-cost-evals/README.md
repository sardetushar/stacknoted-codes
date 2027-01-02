# Cut an agent's token use without losing the cases that matter

Companion code for the StackNoted guide "Cut AI agent token costs without lowering quality: an eval-gated method".

`shipping.py` counts the tokens sent by a shipping agent with four setups. `gate.py` compares them on development cases, then accepts or rejects each one on held-out cases.

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python gate.py
python -m pytest -q
```

Token counts use LangChain's approximate counter. A small function that follows the rules stands in for the model.

Read the full guide: https://stacknoted.com/blog/reduce-ai-agent-token-cost-evals/
