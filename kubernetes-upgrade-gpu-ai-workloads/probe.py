"""Sends two kinds of traffic to each Service and prints one line per result: time, service, kind, outcome."""
import sys
import threading
import time
import urllib.error
import urllib.request

GENERATION = 8  # seconds a pretend answer takes


def call(service, kind, seconds):
    begun = time.time()
    try:
        with urllib.request.urlopen(f"http://{service}:8000/generate?seconds={seconds}", timeout=seconds + 2) as answer:
            outcome = answer.read().decode()
    except urllib.error.URLError:
        outcome = "FAILED"  # never connected
    except OSError:
        outcome = "CUT"  # connected, then the server went away before the answer was complete
    print(f"{begun:.2f} {service} {kind} {outcome}", flush=True)


def loop(service, kind, seconds, every):
    while True:
        threading.Thread(target=call, args=(service, kind, seconds), daemon=True).start()
        time.sleep(every)


for name in sys.argv[1:]:
    threading.Thread(target=loop, args=(name, "short", 0, 0.5), daemon=True).start()
    threading.Thread(target=loop, args=(name, "long", GENERATION, 1), daemon=True).start()
threading.Event().wait()
