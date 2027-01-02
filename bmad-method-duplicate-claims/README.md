# BMad Method v7 lab · Retrying an insurance claim

The starter files a second case when the first receipt is lost. Use [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD) to plan and review a fix, or run the reference implementation directly. All records are fictional.

## Run the reference

From this directory, use Python 3.11+ with SQLite 3.24+ and the standard library. No package install, model or key is needed. On Windows, substitute `py -3` if necessary.

```sh
python demo.py
python -m unittest -v
```

Expected output (tenant, request key, cents, outcome and optional claim ID), followed by nine passing tests.

```text
A r-17 12500 created 1
A r-17 12500 replayed 1
A r-17 15000 conflict
A r-18 12500 created 2
B r-17 12500 created 3
```

Each run creates temporary database files and removes them afterward. The starter and reference use different schemas. Never point the lab at an existing database.

## Try the exercise without the solution

Choose a **new** folder outside this checkout. For example, from the example folder in a standard clone use the following commands. Git needs a configured author for local commits.

```sh
python make_lab.py ../../claim-lab
cd ../../claim-lab
git init
git add -- .gitignore BRIEF.md claims.py demo.py test_claims.py
git commit -m "Reproduce duplicate claims on retry"
git switch -c fix/retry
python -m unittest -v
```

Five failures are expected. Run `python demo.py` to see the first two calls create different records. Open only the new directory in your coding assistant. The generator copies the [brief](BRIEF.md), [broken version](starter/claims.py), demo and tests. It refuses to overwrite a directory.

## Optional BMad walkthrough with Codex

Use Git, Node.js 22+, npm, Python 3.11+, uv and a configured Codex environment. The installer fetches external skills. Review the [installer](https://github.com/bmad-code-org/bmad-installer) and use a disposable repository without secrets or real records. Model access and charges depend on your provider.

In the lab terminal (use `npx.cmd` on Windows if necessary):

```sh
npx --yes bmad-method@7.2.1 install -m method -t codex --no-telemetry -y
npx --yes bmad-method@7.2.1 status --no-telemetry
```

Reopen the lab in Codex so it discovers the project skills. In chat, invoke `$bmad setup`. Resolve pending questions. The lab has no design system and keeps all code in one repository. Recheck status in the terminal. The package version pins the CLI. Check `skills-lock.json` for the resolved skill revision.

For a plan checkpoint on each build in this lab, create `_bmad/custom/bmad-build.toml` with the following contents. If it exists, edit only the relevant key.

```toml
[workflow]
route = "full"
```

Review the generated files with `git status --short`. Keep setup separate from the fix. Make a local baseline commit of the reviewed setup or locally exclude generated paths in `.git/info/exclude`. Start the build with a clean working tree. Keep this lab local.

In a fresh Codex chat, try this prompt using the installed skill picker if needed.

> $bmad-build Use the full route. Read BRIEF.md and reproduce the failures. Before editing, explain how to distinguish a retry from a second identical claim. Show what happens when two workers disagree about the amount. Wait for my approval of the plan. Change only claims.py. Keep the tests intact. Do not push.

Check the proposed plan against every row of the brief. Reject any design that collapses two different keys for the same policy and amount. After approving a suitable plan, run the tests and demo yourself. The workflow can commit locally. Inspect both committed and uncommitted changes against the setup commit.

In a fresh chat, identify the baseline commit and ask for a second look if needed.

> $bmad-code-review Review the claims.py diff since the baseline commit I provide. Look for a lost reply, a changed policy, and competing writers. Which test would catch each defect? Report findings without making edits.

These are suggested prompts. The reference is an independent implementation. The installer, setup helper, route selection and Python results were checked locally. An interactive model run is left to the reader.

## Review the fix

- [claims.py](claims.py) uses a unique tenant/key pair and a targeted SQLite conflict clause. The same transaction checks the first record before returning its ID.
- [test_claims.py](test_claims.py) checks first submission, lost receipt, new intent, tenant separation, changed policy and amount, invalid input, and two concurrent scenarios with separate database connections.
- To check the tests, change the reference comparison in a disposable copy to `if saved_policy != policy:`. Run the suite. The changed-amount and concurrent-conflict tests should both fail.

This exercise models one local database under light contention. It assumes a trusted tenant, keys retained across retries, one currency and no deletes. It omits migrations, authentication, lock recovery, event delivery, payouts and claim adjudication. A new key can still describe the same real incident. See [BMad build guidance](https://docs.bmad-method.org/build/build-a-change/) and [SQLite UPSERT](https://www.sqlite.org/lang_upsert.html).

Read the full guide: https://stacknoted.com/blog/bmad-method-duplicate-claims/
