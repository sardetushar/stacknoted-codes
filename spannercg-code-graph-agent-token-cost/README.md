# Code graph retrieval lab
Install requirements.txt or requirements-lock.txt in an isolated Python environment. Run python graph_lab.py and python -m unittest -v. Tested Python 3.14.7, langchain-core 1.9.5, tiktoken 0.12.0 on Windows. Public o200k_base vocabulary may download on first use. The graph is a synthetic local SQLite/AST model and a real LangChain tool, not SpannerCG or an actual LLM benchmark. All repository content is invented and all tool calls are local. Set LANGSMITH_TRACING=false and LANGCHAIN_TRACING_V2=false if tracing is configured. Compare serialized payload tokens only; no actual provider or Spanner billing. Original code prepared for StackNoted.

Read the full guide: https://stacknoted.com/blog/spannercg-code-graph-agent-token-cost/
