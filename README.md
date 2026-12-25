# StackNoted code examples

Runnable examples from StackNoted. Each folder contains its own setup instructions and tests.

- [A semantic layer for LangGraph agents: counting insurance payments once](langgraph-semantic-layer-insurance-claims/) — Python, SQLite and LangGraph. Run the synthetic claims example without an API key.
- [Build an insurance semantic layer with Python and SQL (Part 2)](insurance-semantic-layer-metric-contract/) - Reconcile two ledgers, replay a reversal and detect offsetting errors with the Python standard library.
- [BMad Method v7 lab](bmad-method-duplicate-claims/) - Fix a duplicate insurance claim on retry with Python, SQLite and nine acceptance tests.
- [Agent guardrails for a fleet claim](agent-guardrails-fleet-claims/) - Test input, tool and output checks with Python and SQLite.
- [Five GenAI engineering labs](genai-engineering-labs/) - Run examples for durable context, KV caching, model routing, hybrid retrieval and structured outputs.
- [Gemini Helium agent migration](gemini-helium-agent-migration/) - Test native Google GenAI continuation signatures, tool response identities and migration configuration.
- [Bounded agent execution controller](agent-persistence-stop-continue-approval/) - Test task completion, retries, denial and release approval using LangGraph.
- [Agent Plugins 1.1 compatibility lab](agent-plugins-portable-hooks-testing/) - Validate portable hooks and skill fixtures against official schemas and execute a real Python hook subprocess.
- [Rattle-inspired contract verification lab](anthropic-rattle-formal-verification-ai-code/) - Explore weak specifications, off-by-one bounds, arithmetic overflow and inconsistent assumptions using Z3; includes an uncompiled Rattle syntax illustration.
- [LangGraph agent state through a Kubernetes upgrade](langgraph-agent-kubernetes-upgrade/) - Interrupt a refund worker in six ways on a kind cluster and count the refunds with Postgres checkpoints, SIGTERM handling and operation keys.
- [GPU node drains without model downtime](kubernetes-upgrade-gpu-ai-workloads/) - Compare failed requests across six drain setups using pretend GPUs and a slow-loading stand-in server.
- [Running an LLM on Kubernetes](run-llm-kubernetes-gpu-scaling-cost/) - Load-test a small model on CPU, scale it on waiting requests with KEDA and work out cost per million tokens.
- [Voice agent interruption latency](voice-agent-interruption-latency/) - Generate three two-track test recordings and check old-answer tail and recovery time with the Python standard library.
- [AI agent harness: remove one control at a time](ai-agent-harness-architecture/) - Run a scripted LangChain agent with and without a permission gate, a call limit and a verifier, and compare what the requester is told.
- [Check agent skills before you install them](agent-skills-security-check/) - Record the exact files you reviewed and refuse a skill that has changed since. Python standard library only.
- [Build an AI agent harness from scratch](build-ai-agent-harness-from-scratch/) - Run one job in plain Python, LangGraph, LangChain and Deep Agents, and find the tools a subagent gets by default.
- [Which instruction files will your coding agent read?](agents-md-claude-md-skill-md-setup/) - Compare what Codex and Claude Code load, and flag conflicting commands. Python standard library only.
- [AI agent approvals that cover one action, once](ai-agent-permissions-approval-workflow/) - Tie an approval to one action, one state and one use, and compare it with a plain pause.
- [Give an AI agent its own identity and a smaller token](ai-agent-authentication-authorization/) - Exchange a user's token for a narrower one, with a local stand-in for the identity provider.
- [Follow and break an MCP sign-in](mcp-oauth-authorization-flow/) - Record each request of an MCP OAuth sign-in, then see which error each wrong setting causes.
- [Keep an agent on its task when a ticket gives it orders](indirect-prompt-injection-ai-agents/) - Test task scope with a scripted model that always obeys the hostile text.
- [Stop a false memory, and remove it completely](ai-agent-memory-security-poisoning/) - Track where each memory came from and remove every copy that depends on a false one.
- [Ask a sandbox seven harmless questions](ai-agent-sandbox-docker-gvisor-microvm/) - Compare a plain process, Docker and gVisor, and make a proxy the only way out.
- [Recover an agent without paying twice](durable-execution-ai-agents/) - Kill real worker processes around a payment and compare four ways to recover.
- [Hand work to another agent and check what comes back](multi-agent-orchestration-a2a-vs-mcp/) - Test a coordinator against late, repeated and mixed-up replies.
- [Stop, continue and limit a long-running agent](long-running-ai-agents-pause-resume-budget/) - Check whether call limits, retries and a stop survive a restart.
- [Test whether your agent evals notice a missing control](ai-agent-evaluation-harness/) - Switch off one control at a time and see which cases fail.
- [Cut an agent's token use without losing the cases that matter](reduce-ai-agent-token-cost-evals/) - Use held-out cases to catch a saving that removes a safety note.
- [A complete multi-agent harness, broken in six places](production-ai-agent-architecture/) - Run one order through a small LangGraph system and break each part in turn.
- [KV cache and prefix caching, with real timings](llm-kv-cache-prefix-caching-prefill-decode/) - Time a local model on cold, repeated and changed prompts and see how many tokens the server reused. Python standard library only.
- [Five ways to ask a model for JSON](structured-outputs-constrained-decoding-tool-calls/) - Count unreadable replies, wrong quotes and needless refusals in 270 saved replies, or collect your own with a local model.
