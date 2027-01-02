# KV cache and prefix caching, with real timings

Companion code for the StackNoted guide "KV cache and prefix caching, explained with real timings".

`measure.py` asks a local model questions about a made-up returns manual and saves how long the first word took and how many prompt tokens the server reused. It needs Python only, no packages. `timings.jsonl` holds our 51 timings.

```sh
ollama pull qwen3.5:4b              # 3.3 GB, from https://ollama.com/download
ollama create shop-test -f Modelfile
python measure.py --out my-timings.jsonl     # about 20 minutes on our laptop
```

Close other programs first. Your seconds will differ, and a graphics card is much faster. Compare the reused tokens, which don't depend on the speed of the computer. To test another model, use `--model`.

Tests: `python -m pip install pytest==9.2.0`, then `python -m pytest -q`. They need no model.

Tested with Python 3.14.7 and Ollama 0.40.25.

Read the full guide: https://stacknoted.com/blog/llm-kv-cache-prefix-caching-prefill-decode/
