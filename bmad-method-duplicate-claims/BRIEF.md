# One receipt for a retried claim

A customer presses Submit. The insurer saves the claim, but the response never arrives. The customer retries. A second case now lands in the adjuster's queue.

The client creates a request key once per intended submission and keeps it across retries. The service supplies a trusted tenant ID. Two subsidiaries can independently issue the same key. Policy IDs and amounts alone cannot identify a request.

## Acceptance examples

Start with an empty database. Each row follows the previous row. Amounts are positive integer cents in one currency. IDs are illustrative.

| Tenant | Key | Policy | Cents | Expected result | Stored rows |
| --- | --- | --- | ---: | --- | ---: |
| A | r-17 | P-4 | 12500 | Created 1 | 1 |
| A | r-17 | P-4 | 12500 | Replayed 1 | 1 |
| A | r-17 | P-4 | 15000 | Conflict | 1 |
| A | r-17 | P-9 | 12500 | Conflict | 1 |
| A | r-18 | P-4 | 12500 | Created 2 | 2 |
| B | r-17 | P-4 | 12500 | Created 3 | 3 |

- A replay returns the original ID with `created=False`. A conflict raises `Conflict` and leaves the first record intact.
- When two workers submit the same request concurrently, one creates and one replays. If the details differ, one creates and the other gets a conflict. Either worker may win.
- Compare the policy and amount exactly, after the existing validation. Keep text identifiers case-sensitive. Preserve the invalid-input behavior.
- Keep the signatures, receipt type and existing columns. Change only `claims.py`. Use the Python standard library with one fresh SQLite file per test.
- The tests and demo are fixed. Run `python -m unittest -v` and `python demo.py`. Explain how the stored rows substantiate the receipts.

## Scope

No real data, network service, live database migration, email, payment or attempt to detect duplicate incidents. A new key represents new intent in this exercise. Record any assumption a real client would need to meet before shipping this change.
