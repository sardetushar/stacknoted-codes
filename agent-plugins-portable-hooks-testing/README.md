# Agent Plugins hook compatibility lab
Python 3.14.7. From this directory install requirements.txt or requirements-lock.txt, then run python harness.py and python -m unittest -v. Official 1.1.0 schemas are included unchanged, with attribution and Apache-2.0 license under schemas/. The harness is a synthetic fixture: it launches only the supplied Python handler and never installs a plugin or invokes a requested agent tool. Original example code prepared for StackNoted.

Read the full guide: https://stacknoted.com/blog/agent-plugins-portable-hooks-testing/
