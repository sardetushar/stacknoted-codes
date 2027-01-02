# Data lineage for AI answers: trace a number back to its rows

Companion code for the StackNoted guide "Data lineage for AI answers: trace a number back to its rows".

A made-up shop receives one file per branch and day. One payment has a slipped decimal point. Six answers are given over two weeks, each with a receipt, and the wrong ones are traced back to the file and line that caused them.

| File | What it does |
| --- | --- |
| `store.py` | Loads the files, keeps old rows, and shows the data as it was after any load |
| `receipt.py` | Answers a question and saves the query, data version, number and columns |
| `trace.py` | Repeats an answer, splits it by order and finds the rows behind it |
| `demo.py` | The whole example from start to finish |
| `missing.py` | The same search with one record missing at a time |
| `agent_tool.py` | The LangChain tool that saves a receipt |
| `event.py` | The receipt as an OpenLineage event |
| `output.txt` | Output of `demo.py`, then `missing.py`, from our run |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
python missing.py
python -m pytest -q      # about half a minute
```

No model, API key or server is used.

Read the full guide: https://stacknoted.com/blog/data-lineage-ai-answers/
