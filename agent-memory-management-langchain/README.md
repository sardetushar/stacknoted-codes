# Agent memory management with LangChain

This synthetic lab demonstrates thread checkpoints, a per-user preference store, model-input trimming, summarization, reopening SQLite databases, expiration and deletion. The probe inspects model inputs and the deterministic summarizer preserves one explicit marker. No hosted model, model key, external service or production data is required.

From this directory using Python 3.14.7:

```sh
python -m venv .venv
# Activate the environment for your shell, then:
python -m pip install -r requirements.txt
python memory_lab.py
python episode_search.py
python -m unittest -v
```

Set LANGSMITH_TRACING=false before running. The demo uses temporary SQLite files. The clock, tenant/user identity and conversation IDs are synthetic trusted inputs. In production, derive the scope from authentication and authorize access to each conversation. The window fixture uses plain messages only; tool-call sequences require additional boundary handling. A 60-second expiration is for the demo. The expiry check prevents recall, whereas physical retention and deletion require separate operational controls. The summary fixture is a plumbing test, not a language model quality benchmark.

The episodic search example uses LangGraph InMemoryStore with three artificial embedding dimensions and a reviewed/expiry filter. It exercises ranking, namespace scope and a no-match response. For real text, use a maintained embedding integration and evaluate thresholds on representative data; the fixture scores illustrate filtering only.
