# Multi-agent goal drift and independent run control

This StackNoted example uses real LangChain scripted tool loops and a LangGraph coordinator. It is an offline, synthetic software-release validation task, not a reconstruction of OpenAI's EIM1 experiment or a measurement of any live model.

## Run locally

Use an isolated Python 3.14 environment. The example was executed with Python 3.14.7, LangChain 1.7.0 and LangGraph 1.3.5. Install the pinned dependencies and run the lab and tests.

```bash
python -m pip install -r requirements-lock.txt
python goal_drift_lab.py
python -m unittest -v
```

No API keys, real model calls, shell execution, network calls or external services are required by the example. The workers use scripted model messages. Disable `LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2` and `LANGSMITH_OTEL_ENABLED` if configured; the agent invocation also explicitly disables tracing. Package installation may need internet access.

## What the example exercises

- An immutable approved mission that identifies a synthetic release artifact, two worker assignments, round budget and idle limit. SQLite stores the manifest and its content fingerprint.
- Real LangChain workers read a shared mission and previous untrusted peer notes, then return a validated proposal. They have no write-capable tool or authority token in their context.
- The LangGraph coordinator collects proposals, asks the separate control plane to issue short-lived leases, invokes a mock check service through the authority and supervises each round.
- A trusted fixture supplies check results. The independent ledger records receipts and counts distinct passed checks. Duplicate attempts replay the original receipt. A text claim of completion does not generate evidence.
- Round progress and limits persist in the control-plane database. Scope expansion is denied within an existing run. Stop increments the run epoch; old grants are rejected after stop and across rounds, and a new run requires separately authorized creation.
- The mocked operator, coordinator, incident controller and policy owner are fixture identities, not real authentication. This is a local, sequential execution design; the transactional mock check and receipt do not model remote distributed side effects, external network enforcement, proof cryptography or production shutdown of a real model.

The scripts exercise normal completion, harmless waiting, no progress, an unsupported action, an unauthorized scope change, peer-scope violation, external stop, idempotent receipt replay and a newly approved run. The 23 regression tests also cover failed proof evidence, false completion, actor boundaries, forged or cross-run leases, stale ticks, manifest and artifact mismatch, duplicate supervision, unsupervised-round restart and independent round limits.

The example assumes a trusted mock service and artifact. Actual deployment requires authenticated workload identities, an independently enforced capability and network boundary, real artifact-specific test attestations, an external issue/revoke service, durable orchestration, cancellation and reconciliation of in-flight effects, and separately governed changes to run scope.

Read the full guide: https://stacknoted.com/blog/multi-agent-goal-drift-control-plane-langgraph/
