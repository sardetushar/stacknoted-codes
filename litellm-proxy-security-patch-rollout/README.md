# LiteLLM rollout evidence lab

Run with Python 3.14 (standard library only).

- `python rollout_gate.py mixed.json` exits 1 with HOLD.
- `python rollout_gate.py ready.json` exits 0 with PASS_FOR_THIS_GATE.
- `python -m unittest -v` runs the regression suite.

Invented replica names and digests, synthetic checks and disposition records. No network, credentials, proxy or infrastructure. The gate consumes a trusted fresh inventory, approved artifact provenance and reviewer evidence; it does not gather or authenticate those facts. Version table covers only the public stable package branches up to 1.116, checked on January 2, 2027 against every advisory published by December 28, 2026. Enterprise builds, prereleases, custom builds and later branches require manual review. Recheck current vendor advisories and release notes before using any rule in production. Required rotation complete means scope and disposition documented by authorized responders, including a documented decision when no rotation was required. Original StackNoted example.

Read the full guide: https://stacknoted.com/blog/litellm-proxy-security-patch-rollout/
