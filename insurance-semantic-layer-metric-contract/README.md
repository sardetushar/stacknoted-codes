# Insurance semantic layers, Part 2

Two subsidiaries can submit $70,000 and $30,000 and get the group total exactly right. The ledgers say $60,000 and $40,000. This example checks each result against an independent control before reporting the total.

Read [Part 2, the technical walkthrough](https://stacknoted.com/blog/insurance-semantic-layer-metric-contract/) or start with [Part 1, the enterprise design](https://stacknoted.com/blog/enterprise-semantic-layer-insurance/).

## Run locally

Use Python 3.11 or newer with SQLite 3.37.0 or newer. There are no third-party packages. All records are fictional. Each run creates two independent in-memory databases and closes them on exit.

Extract the repository ZIP or clone the repository. In the directory containing this README and [storm.py](storm.py), run the following commands.

```sh
python -c "import sqlite3; print(sqlite3.sqlite_version)"
python storm.py
python storm.py --json
python -m unittest -v
```

If your system uses `python3`, substitute it for `python` in each command.

## Check the result

The default run prints the cutoff followed by paid and cash after recoveries in whole US dollars.

```text
2026-11-30 (120000, 105000)
2026-12-02 (100000, 85000)
Release checks passed
```

Both rows cover November. Unit B learned on 2 December that a $20,000 payment had been reversed effective 30 November. Unit A's $15,000 recovery stays separate from paid. The additional December payment in the final check belongs to a later reporting period.

Use `--json` for the revised snapshot in the article's response format. It prints a local result after reconciliation. It does not start a web service or contact an AI provider.

## Trace a payment

1. In `sample_ledgers`, find movement 2 in unit B. The `P` code maps to a positive payment. Movement 3 links back to it with a `VOID` code.
2. In `load`, follow the sign conversion and original payment check. In `claim_view`, compare the posting period with the date each movement was first known.
3. In `release`, inspect the controls for the requested snapshot. The controls are hand-calculated test fixtures. Real deployments need a source of independent verification.
4. In [test_storm.py](test_storm.py), start with `test_offsetting_errors`. Change either submitted amount and see which check fails first.

The packaged demo passes the databases explicitly so every test starts with fresh data. It assumes trusted ISO dates, fixed claim membership, full reversals and one currency. The access controls, distributed ingestion and identity resolution discussed in the article remain design considerations.
