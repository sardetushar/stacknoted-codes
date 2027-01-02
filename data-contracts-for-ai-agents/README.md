# Data contracts for AI agents: seven changes to one file

Companion code for the StackNoted guide "Data contracts for AI agents: catch changes that give wrong numbers".

A made-up shop's nightly sales file is changed in seven ways. A data contract checks each file, and a small AI model answers a question from it as if nothing had happened.

| File | What it does |
| --- | --- |
| `feed.py` | Writes the file, as usual or with one of the changes. Try `python feed.py "column renamed"` |
| `contract.yaml` | The contract, in Open Data Contract Standard 3.2.0 |
| `contract-next.yaml` | A new version, to compare with the first |
| `gate.py` | Checks a file and keeps the last one that passed |
| `levels.py` | Shows which part of the contract notices each change |
| `agent.py`, `bench.py` | The agent, and the questions we asked it |
| `Modelfile` | The model's settings, with its penalty for repeated words set to 0 |
| `replies.jsonl` | Every reply from our run |

Tested with Python 3.14.7. Exact package versions are in `requirements.txt`. The Data Contract CLI needs DuckDB 1.5, so use a separate environment for this folder.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python feed.py
python gate.py sales.csv
python levels.py         # about half a minute
datacontract breaking contract.yaml contract-next.yaml
python -m pytest -q      # about a minute
```

On Windows, put the folder somewhere with a short path, such as `C:\code`. One of the packages has very long file names, and the installation fails in a deep folder.

To ask the model yourself, install [Ollama](https://ollama.com/download), then run:

```sh
ollama pull qwen3.5:4b   # 3.3 GB
ollama create shop-test -f Modelfile
python bench.py --out my-replies.jsonl
```

No API key is used, and nothing leaves your computer apart from the downloads.

Read the full guide: https://stacknoted.com/blog/data-contracts-for-ai-agents/
