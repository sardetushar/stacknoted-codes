# Apache Ossie: moving eight dbt metrics between tools

Companion code for the StackNoted guide "Apache Ossie explained: we moved eight dbt metrics and checked every number".

Eight metrics from a made-up shop go from dbt to an Apache Ossie file, back to dbt and on to OrionBelt. The same questions are asked at each stop and the answers are compared.

| File | What it does |
| --- | --- |
| `move.py` | Moves the metrics, asks every tool for the numbers and prints them with the converters' warnings |
| `own_file.py` | Tries the Ossie file that dbt writes by itself with three converters and a second dbt project |
| `dbt/` | The dbt project with the eight metrics |
| `shop.py` | Creates the shop: 484 orders with refunds, cancelled orders, staff tests and two currencies |
| `test_move.py` | The tests, including dbt's numbers against answers worked out in plain Python |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`. The Ossie packages weren't on PyPI on 25 December 2026, so they're installed from GitHub at fixed commits, and you need Git.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python move.py
python own_file.py
python -m pytest -q
```

The tests take about two minutes, because they run dbt several times. No account or API key is used. Check OrionBelt's licence before you use it in a product of your own.

Read the full guide: https://stacknoted.com/blog/apache-ossie-open-semantic-interchange/
