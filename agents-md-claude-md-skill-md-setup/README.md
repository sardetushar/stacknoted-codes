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
