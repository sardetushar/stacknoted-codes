# Parallel inventory lookups in Python

Replay a synthetic assistant message requesting two read-only stock checks. The example starts after the model response has been parsed. It runs offline after installation and requires no credentials.

Use Python 3.12, create a virtual environment, and run these commands inside this folder with the environment active.

```sh
python -m pip install -r requirements.txt
python parallel_stock.py
python parallel_stock.py --timeout-dock
python -m unittest -v
```

In the first run, PEN-2 finishes first. The call for DOCK-7 receives 12 and the call for PEN-2 receives 0. The second run returns a timeout for the dock and a genuine zero for the pen. The eight-call cap and 250 ms timeout are example settings. The inventory, service timing and assistant turn are fixtures.
