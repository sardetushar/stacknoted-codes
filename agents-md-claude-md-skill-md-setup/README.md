# Which instruction files will your coding agent read?

Companion code for the StackNoted guide "AGENTS.md vs CLAUDE.md vs SKILL.md: a tested setup for long-running coding agents".

`whatloads.py` applies the documented default loading rules of Codex and Claude Code to a repository and warns about skipped files, missing paths and conflicting test commands. It does not start either product.

Python 3.10 or later, standard library only. Tested with Python 3.14.7.

```sh
python whatloads.py PATH_TO_REPOSITORY
python demo.py
python -m unittest -v
```

Rules read from the documentation on 24 December 2026.


## Recovery benchmark (30 Dec 2026)

Python 3.14.7 standard library. Download tasks.json, acceptance.json, reviewed-answers.json and evaluate.py into the same folder. Check returned code manually before executing it. `python evaluate.py` reproduces the offline scoring (the narrow restricted-builtins check is not a general sandbox). `prompt.txt` is the exact prompt sent once to each authenticated CLI with tool use disallowed/requested off. Do not send acceptance.json to the assistant. Codex CLI 0.180.0-alpha.5.1, default model not surfaced in events; Claude Code 2.1.283, reported claude-opus-5-5. Timings 19.506 s and 13.777 s, concurrent one-shot requests. No comparable cost measured. Both 8/8 tasks, 34/34 output and no-input-mutation cases. Buggy baseline 0/8 tasks, 13/34 cases. Separate post-hoc exploratory retry header tests: 2/2 vs 0/2, both 5,000 digits; not original score. One prompt-only experiment, not an end-to-end repository-agent benchmark.

For a new optional run with installed authenticated CLI access, `python run_benchmark.py codex --out private-codex-run` or `python run_benchmark.py claude --out private-claude-run`. These use existing subscription allowances; no model purchase or API key is required by the fixture. Raw transcripts stay private. Review generated code and copy only the accepted answer mapping into reviewed-answers.json for offline scoring. The measured results are in run-metadata.json and results.json; prior answers do not predict future tool behavior.

Read the full guide: https://stacknoted.com/blog/agents-md-claude-md-skill-md-setup/
