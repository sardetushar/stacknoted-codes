# Agentic SOC analyst with LangChain and LangGraph

This StackNoted lab uses synthetic security records, deterministic scripted LangChain model messages and a real LangGraph coordinator. It demonstrates tenant-scoped alert correlation, evidence-grounded investigation and independently approved mock containment.

## Run locally

Use an isolated Python 3.14 environment. Tested with Python 3.14.7, LangChain 1.7.0, LangChain Core 1.9.5, LangGraph 1.3.5, LangSmith 0.18.0 and Pydantic 2.14.4.

```bash
python -m pip install -r requirements-lock.txt
python soc_lab.py
python -m unittest -v
```

Package installation may require internet access. The program uses synthetic fixtures and a temporary SQLite database. No API key or external model, live security service, network scan, endpoint isolation, or account change is required. The agent invocation explicitly disables LangSmith tracing; disable `LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2` and `LANGSMITH_OTEL_ENABLED` in your environment if configured.

## Expected behavior

- Two distinct sensor observations about the same tenant/account/asset within a 15-minute seed window produce a high-severity escalation. An exact retransmission is deduplicated, while a conflicting duplicate is rejected. The inventory mapping is independent of alert notes.
- Isolated evidence stays under review. An independently matched change record creates a low-severity benign candidate that still needs review. The model's output is validated; unsupported evidence and disagreements never create a response approval.
- The investigation and response-planning agents have a read-only case tool. Runbook and intelligence notes are context. The coordinator independently checks required evidence, disposition and target.
- A trusted fixture broker registers a fingerprinted case snapshot in SQLite. An analyst may approve or deny its exact digest. Approval expires after five logical ticks. Changed evidence requires new approval, and the case identity cannot change under an existing case ID.
- The mock response service checks the exact current approved snapshot before committing one receipt. Replay after restart returns the earlier effect instead of creating a second receipt. A receipt records simulated containment, not incident resolution.

The eight CLI scenarios produce one approved mock containment receipt, six manual reviews and one denial, with an idempotent retry. The 29 regression tests also cover invalid sensor types, cross-tenant and time-window filtering, inventory binding, fabricated evidence, false-negative disagreement, wrong targets, unauthorized principals, duplicate effects, approval expiry, snapshot changes, clock checks and stored snapshot integrity.

## Scope and production integration

The schema is a small vendor-neutral event fixture inspired by normalized cybersecurity records; it is not an OCSF implementation. The local inventory and change registry are trusted synthetic inputs. The hard-coded rule baseline and scripted replies exercise implementation boundaries, not live-model threat detection efficacy. The runbook and intelligence note are fixed, versioned fixture documents rather than a vector-search implementation. Analyst and broker names stand for authenticated fixture principals. The ledger's case digest checks snapshot consistency; its correctness assumes trusted ingestion and access-controlled storage.

The local transaction combines a mock effect with its receipt. Real deployment requires independently authenticated workload and reviewer identities, tenant-scoped data access, protected source evidence, production semantic mappings, authorization and idempotency at the receiving service, durable orchestration, cancellation and in-flight effect reconciliation, audit retention and incident recovery. No actual target service is contacted. Use organization-approved telemetry and integration testing before granting response rights.

Read the full guide: https://stacknoted.com/blog/agentic-soc-ai-cybersecurity-langgraph/
