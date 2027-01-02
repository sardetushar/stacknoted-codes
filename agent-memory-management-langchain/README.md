# Agent memory management with LangChain

Small experiments for the StackNoted guide on LangChain agent memory. All names, IDs and conversations are invented.

| Script | What it shows | Needs a model |
| --- | --- | --- |
| `memory_lab.py` | Full history, recent window and summary, plus preferences, expiry and deletion | No |
| `restart_check.py` | What `InMemorySaver` and `SqliteSaver` hold after a process ends abruptly | No |
| `summary_cutoff.py` | Which messages reach the summariser at different `trim_tokens_to_summarize` values | No |
| `state_field.py` | A value in its own state field outlives a summary that drops it | No |
| `episode_search.py` | Search filters for owner, review status, expiry and score | No |
| `compression_loss.py` | Which exact facts survive three rounds of summaries | Ollama with `qwen3.5:4b` |

Tested with Python 3.14.7. Set `LANGSMITH_TRACING=false` first.

```sh
python -m venv .venv
# Activate the environment for your shell, then:
python -m pip install -r requirements.txt
python memory_lab.py
python restart_check.py
python summary_cutoff.py
python state_field.py
python episode_search.py
python -m unittest -v
```

To repeat the real-model test, install Ollama, run `ollama pull qwen3.5:4b`, then `python compression_loss.py --seeds 3`. Each summary took about a minute on a laptop processor. Your output can differ. Our saved results are in `compression_results.json`.

Limits: the demo uses temporary SQLite files and a synthetic clock. The tenant and user are trusted inputs here. In production, take them from authentication and check access to each conversation. The window example uses plain messages without tool calls. The search example uses hand-made vectors, so it tests the filters and not an embedding model. `compression_loss.py` looks for each value by pattern, so it shows that a value is present in the summary, not that the sentence around it is right.

Read the full guide: https://stacknoted.com/blog/agent-memory-management-langchain/
