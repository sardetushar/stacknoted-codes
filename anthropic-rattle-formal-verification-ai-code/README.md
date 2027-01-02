# Rattle-inspired contract verification lab

This independently authored lab uses Z3 to model selected arithmetic expressions and check preconditions and postconditions. It does not invoke Anthropic Rattle, AnTT or an x86 compiler. The four scenarios cover weak quotas, half-open index ranges, unsigned 8-bit arithmetic and contradictory preconditions.

Tested with Python 3.14.7 and Z3 4.15.4.0 on Windows. Use a fresh Python virtual environment. From this directory:

    python -m pip install -r requirements.txt
    python contract_lab.py
    python -m unittest -v

PROVED_IN_MODEL means the solver returned UNSAT for the encoded precondition and negated postcondition, after checking the precondition was satisfiable. COUNTEREXAMPLE means SAT and prints an example input. A SAT model can differ across versions. The examples are pure, synthetic mathematical models and do not establish correctness of arbitrary Python or Rattle binaries.

The illustrative-rattle/quota.rt file contains an original syntax illustration and is not a complete buildable crate. It was not compiled or proven by AnTT here. See upstream https://github.com/anthropics/rattle for language documentation, known limitations and build requirements.

Read the full guide: https://stacknoted.com/blog/anthropic-rattle-formal-verification-ai-code/
