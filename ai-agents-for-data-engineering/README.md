# AI agents for data engineering: what should they be allowed to change?

Companion code for the StackNoted guide "AI agents for data engineering: what should they be allowed to change?".

A nightly dbt load fails because the amount column in the file has become two. Six possible fixes run on a copy of the project and the data. Three checks then decide how far each one gets.

| File | What it does |
| --- | --- |
| `night.py` | Creates the warehouse as it was last night, and tonight's changed file |
| `dbt/` | The project: one table that adds new orders every night, with dbt's own tests |
| `fixes.py` | The six fixes. One is right |
| `gates.py` | Runs a fix on a copy, checks which files it changed and compares the copy with last night |
| `compare_levels.py` | Tries all six fixes and prints what stopped each one |
| `ask_model.py` | Lets a local model fix the load, eight times with up to three tries, and puts each fix through the same checks |
| `proposals.jsonl` | Every try from our runs |
| `Modelfile` | The model's settings, with its penalty for repeated words set to 0 |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python compare_levels.py
python -m pytest -q
```

The tests take one to two minutes, because each fix is a dbt run.

To ask the model yourself, install [Ollama](https://ollama.com/download), then run:

```sh
ollama pull qwen3.5:4b   # 3.3 GB
ollama create shop-test -f Modelfile
python ask_model.py my-proposals.jsonl
```

This runs SQL written by a model. It runs on a copy, and DuckDB can't open other files, but dbt itself runs as you. Use a container if you change the prompt or the model.

Read the full guide: https://stacknoted.com/blog/ai-agents-for-data-engineering/
