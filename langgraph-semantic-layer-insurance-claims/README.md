# A semantic layer for LangGraph agents

How much did we pay on December claims? Two different interpretations give different answers. This example asks for clarification, then uses a named SQL query to calculate the chosen metric.

The demo runs with synthetic data, an in-memory SQLite database and a scripted planner. It needs no account, API key or external database. Each run starts fresh.

## Run the demo

Download the repository ZIP using **Code → Download ZIP** on GitHub and extract it, or clone the repository. Open a terminal in the `langgraph-semantic-layer-insurance-claims` folder beside `claims.py`.

With [uv](https://docs.astral.sh/uv/) installed, run these commands. The first run downloads the dependencies.

```sh
uv run --python 3.12 --with-requirements requirements.txt claims.py
uv run --python 3.12 --with-requirements requirements.txt python -m unittest -v
```

Alternatively, use an activated Python 3.12 virtual environment.

```sh
python -m pip install -r requirements.txt
python claims.py
python -m unittest -v
```

## Read the results

Claim C1 was reported in November and has two separate $500 payments in December, plus three documents. Claim C2 was reported in December and has no payments.

| Calculation | Expected USD | Explanation |
| --- | ---: | --- |
| Sum after joining payments to documents | 3,000 | Each transfer appears three times |
| Sum of distinct dollar amounts | 500 | Equal amounts collapse into one value |
| Sum of payments with a matching document | 1,000 | An existence check keeps the two payment IDs |
| `cash_paid` | 1,000 | Payments made during December 2026 |
| `reported_claims_paid` | 0 | Claims first reported in December, paid through December 31 |

The program simulates both answers to the clarification question. Look for these two result lines.

```text
Payments made in December 2026 | USD 1,000 | [('C1', 1000)]
December 2026 reports, paid through Dec 31 | USD 0 | [('C2', 0)]
```

## Explore the code

- [claims.py](claims.py) includes the sample tables, join comparison, metric definitions, LangGraph routing, interrupt and resume calls, and the optional structured-output adapter. The packaged version passes the database explicitly so tests can isolate each scenario.
- [test_claims.py](test_claims.py) covers duplicate amounts, missing documents, date boundaries, zero-payment claims and invalid choices. A SQL trace verifies that the workflow waits for clarification before querying.
- [requirements.txt](requirements.txt) pins the direct dependencies. SQLite comes with Python.

For an experiment, add a fourth document for C1, then add another $500 payment with a new ID. Only the payment should change `cash_paid`. See `test_one_more_document_then_one_more_payment`.

To supply a model, call `build_agent(db, model)` with a configured chat model supporting structured output. Invoke the graph with a unique thread ID for each conversation. If it interrupts, present the options and resume with the selected key on the same thread. The tests use simulated responses. They check routing and validation, leaving live model accuracy unmeasured.

This example uses whole US dollars, one fixed reporting period and process-local checkpoints. It demonstrates analytics on fictional data. Keep real claim records out of the demo.

## Further reading

The metric design draws on sections 3.4.1 and 4.1 of [Shute, Zheng and Kudtarkar, CIDR 2026](https://vldb.org/cidrdb/papers/2026/p11-shute.pdf). See also [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and [SQLite aggregation](https://www.sqlite.org/lang_aggfunc.html).

Read the full guide: https://stacknoted.com/blog/langgraph-semantic-layer-insurance-claims/
