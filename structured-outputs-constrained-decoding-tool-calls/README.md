# Five ways to ask a model for JSON

Companion code for the StackNoted guide "Structured outputs and constrained decoding for LLM tool calls".

`bench.py` sends 18 made-up purchase requests to a local model, three times each, in five reply formats. `score.py` counts what came back. `replies.jsonl` holds our 270 replies, so you can count them again without a model.

```sh
python -m pip install -r requirements.txt
python -m pytest -q          # needs no model
python score.py              # counts our saved replies
```

To collect your own replies:

```sh
ollama pull qwen3.5:4b       # 3.3 GB, from https://ollama.com/download
ollama create quote-test -f Modelfile
python bench.py --out my-replies.jsonl
python score.py my-replies.jsonl
```

Your counts will differ a little. To test another model, use `--model`. If the run stops, start it again with the same file and it continues.

`quote.py` has the three schemas and the checks. `purchases.py` has the requests and the right answers.

Tested with Python 3.14.7 and Ollama 0.40.25.

Read the full guide: https://stacknoted.com/blog/structured-outputs-constrained-decoding-tool-calls/
