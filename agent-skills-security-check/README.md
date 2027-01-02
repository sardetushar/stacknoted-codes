# Check agent skills before you install them

Companion code for the StackNoted guide "Are your agent skills safe? Check skills, hooks and MCP servers before you install".

`skillcheck.py` lists what to read in a skill folder, records a digest for every approved file, and refuses later changes. `demo.py` applies it to harmless versions of one invented skill. No fixture is ever executed.

Python 3.10 or later, standard library only. Tested with Python 3.14.7 on Windows.

```sh
python demo.py
python skillcheck.py config example-config.json
python -m unittest -v
```

An empty `inspect` result is not proof that a skill is safe.

Read the full guide: https://stacknoted.com/blog/agent-skills-security-check/
