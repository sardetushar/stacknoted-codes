# Autonomous HR onboarding with a semantic layer, LangChain and LangGraph

Create an isolated Python 3.14 environment and install requirements-lock.txt. Run python onboarding_lab.py and python -m unittest -v. No API keys or connections to HRIS, identity, ITSM, training, messaging, model or tracing services. Use a fresh environment and disable LANGSMITH_TRACING, LANGCHAIN_TRACING_V2 and LANGSMITH_OTEL_ENABLED if configured.

## Semantic model

- hr_ontology.ttl: RDF/OWL vocabulary, SKOS role/status/risk taxonomy, role labels and glossary definitions, business actions, dependencies' vocabulary, capability types and governed receipt coverage metric definition.
- hr_policy.ttl: reviewed role/action/approval policy facts, dependency relationships, risk classification and exact source-scoped mappings.
- hr_shapes.ttl: machine-readable SHACL constraints for the catalog and normalized hire facts.
- semantic_layer.py: SHACL validation and duplicate/cycle checks, exact HRIS code resolution, SPARQL ancestor query, role contract, approved dependencies, required approval roles, capability/risk mapping, metric definition and version/content fingerprint.

Both synthetic HRIS A FIN-OPS/READY and HRIS B Finance Operations/ONBOARD_APPROVED resolve to Finance/Approved. Finance inherits the staff setup actions and adds restricted FinanceRead. Approval requirements of the restricted action apply to any role policy including it. Unknown mapping, invalid facts, changed catalog content or policy force a controlled hold. The Python semantic API is local; it is not a network service, general OWL inference engine, full data catalog, or production authorization system. The model uses explicit graph queries and SHACL constraints. A production catalog requires controlled signed/reviewed artifact delivery, active-version governance and authenticated mapping provenance.

## Execution and evidence

The actual LangChain agent uses scripted replies and a bounded read-only semantic contract tool. LangGraph persists checkpoints in SQLite and interrupts for separately recorded manager and security approvals. A distinct simulated enterprise-service database holds authoritative hire records, approval evidence, effect receipts and audit. Both databases are temporary and all data is invented. The plan hash includes the source revision, canonical facts, policy version and semantic fingerprint. Reopening a worker with a different semantic catalog invalidates an old pending plan, even if the catalog version label is unchanged. Existing legacy fixture records with canonical codes are migrated.

The receipt coverage metric counts distinct confirmed receipts matching the specific validated plan over required actions. It does not infer employee readiness, continued authorization or course completion. The finance example moves from 0/6 to 6/6. The crash regression counts 1/5 from the service ledger even when the graph checkpoint has not recorded a receipt. The mock adapter commits effect and receipt atomically, and replay returns the same receipt. A live enterprise API would require provider-specific idempotency and authoritative read-after-write reconciliation with controlled compensation.

The 32 tests include the original 17 workflow safety/recovery cases and 15 semantic cases covering taxonomy inheritance, source-scoped mappings, unknown and pending states, SHACL validation, duplicate and malformed catalog facts, cyclic taxonomies, action-level approval and drift, receipt metrics and a legacy migration. Source fixtures are single-process, sequential and local. Real services require authenticated reviewer identities, hire/tenant scope, valid approved artifact versions, expiration/revocation, per-key processing serialization or lease, secure adapter credentials, and separate audit governance. Original StackNoted example.
