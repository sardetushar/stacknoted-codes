# Text-to-SQL evaluation: catch the wrong number that looks right

Companion code for the StackNoted guide "Text-to-SQL evaluation: catch the wrong number that looks right".

SQL that a small model really wrote is graded on several versions of one made-up shop: a tidy one, two sets of orders written by hand, and random ones of different sizes. The result is how many wrong queries each version lets through.

| File | What it does |
| --- | --- |
| `queries.jsonl` | The model's queries, with the question each one was meant to answer |
| `shop.py` | Makes the shops. Each awkward fact can be switched off |
| `questions.py` | The right answers, worked out in plain Python for any shop |
| `grade.py` | Runs every query on every shop and prints the results |
| `output.txt` | Output from our run |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python grade.py          # about a minute
python -m pytest -q
```

No model or API key is needed. The queries were written by a model, so they run in a throwaway in-memory database that can't open files.

Read the full guide: https://stacknoted.com/blog/text-to-sql-evaluation/
