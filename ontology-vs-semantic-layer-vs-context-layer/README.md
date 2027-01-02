# Ontology, semantic layer and context layer: one shop, three models

Companion code for the StackNoted guide "Ontology vs semantic layer vs context layer: one shop, three models".

A made-up online shop with six orders is modelled three ways. Each model gets the same four questions, then one LangChain tool uses all three for a question none of them can answer alone.

| File | What it does |
| --- | --- |
| `shop.py` | Creates the six orders in DuckDB |
| `ontology.ttl` | What exists in the shop and what counts as what, in RDF Schema |
| `dbt/` | The revenue metric as a dbt semantic model |
| `context.yml` | Other names, owners, freshness and hidden columns |
| `models.py` | Loads each model and gives it a small Python interface |
| `ask.py` | Asks each model the four questions |
| `together.py` | The combined tool |
| `output.txt` | Output from our run |

Tested with Python 3.14.7. dbt-metricflow 0.16.0 needs a Python version below 3.15. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python ask.py
python together.py
python -m pytest -q
```

Each command builds the dbt project in a temporary folder first, so expect about a minute. No API key, live model or dbt account is used.

Read the full guide: https://stacknoted.com/blog/ontology-vs-semantic-layer-vs-context-layer/
