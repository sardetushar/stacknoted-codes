# Agent guardrails for a fleet claim

This lab uses one fictional claim and a handler-review queue. Run it with Python 3.11 or later. It needs only the standard library and does not call a model, claims API or external service.

```sh
python demo.py
python -m unittest -v
```

The demo redacts an email, queues one review, replays the original request after approval expires, rejects an unsupported delete and discards a model draft that claims a payment was sent. A fixed message is derived from the actual queue receipt. The original claim state remains intact.

| Boundary | Lab implementation | Production dependency |
| --- | --- | --- |
| Input | Length and intent checks, email masking, supplied screening decisions | Authenticate the request, choose intent on the host, screen all untrusted inputs and validate data handling against your requirements |
| Tools | Strict arguments, scoped principal, tenant constraint, fixture approval, transactional idempotency | Authoritative identity, entitlements, approval UI, protected policy and data stores |
| Output | Compare proposed facts with service evidence and render from a fixed set of messages | Validate source authority, review broader response formats and test channel-specific controls |

`initialize` seeds a fresh temporary SQLite file with synthetic data and one approval from a trusted fixture. The approval binds the operation, tenant, actor, claim, request key and expiry. A matching retry may recover the committed receipt after expiry. The same approval cannot approve a different request key. Other writes and deletes are unavailable. A successful queue action leaves one persisted review and returns the same receipt on retry.

The model output and screening verdicts are scripted. Email masking only covers the demonstrated email form. There is no prompt-injection detector, full sensitive-data detector, moderation service, production identity system or network path in this repository. The tests include role and tenant isolation, altered approvals, expiry, duplicate requests and output validation. The concurrency check exercises a single local SQLite file.

Read the full guide: https://stacknoted.com/blog/enterprise-agent-guardrails-fleet-insurance/
