# Agent observability lab

Create a Python 3.14 virtual environment and install requirements-lock.txt (or requirements.txt for top-level versions). Run python observability_lab.py and python -m unittest -v.

The actual LangChain agent loop, middleware and tools use scripted model messages and local synthetic data. OpenTelemetry SDK produces in-memory spans, counters and a duration histogram. Usage metadata is invented; no model, gateway, vector database, OTLP collector or hosted tracing service is contacted. LangSmith tracing is disabled for the invocation. Use an isolated environment with no external auto-instrumentation, and set LANGSMITH_TRACING=false and LANGCHAIN_TRACING_V2=false before running if your environment has tracing enabled. No API keys required. The printed trace identifier is random. Metrics include all six local runs. All content and telemetry are synthetic, and the trace test verifies that the prompt, tool input, exception details and response are absent.

In production, use approved exporters, authorization and redaction, record actual provider usage, test cross-service propagation and handle exporter failure, asynchronous execution and concurrency explicitly. The example uses a small subset of GenAI semantic attributes and application-specific app.* metrics, not a complete semantic-convention implementation. Original StackNoted example.

Read the full guide: https://stacknoted.com/blog/generative-ai-agent-observability-langchain/
