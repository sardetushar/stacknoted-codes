"""python load.py URL 1,2,4,8,16 [seconds] : hold a number of callers steady and compare speed, CPU and queue.

Standard library only. Every request asks for the same number of tokens, so the levels are comparable.
"""
import json
import statistics
import sys
import threading
import time
import urllib.request

URL, LEVELS = sys.argv[1], [int(n) for n in sys.argv[2].split(",")]
SECONDS = int(sys.argv[3]) if len(sys.argv) > 3 else 12
TOKENS = 32


def ask(number, results):
    body = json.dumps({"prompt": f"Ticket {number}: a customer asks when a refund will arrive. Reply:", "n_predict": TOKENS,
                       "ignore_eos": True, "stream": True, "cache_prompt": False}).encode()
    begun = time.time()
    first, count = None, 0
    with urllib.request.urlopen(urllib.request.Request(f"{URL}/completion", body, {"Content-Type": "application/json"}), timeout=120) as answer:
        for line in answer:
            if line.startswith(b"data:") and json.loads(line[5:]).get("content") is not None:
                first = first or time.time()
                count += 1
    results.append((begun, first - begun, time.time(), count))


def gauges():
    text = urllib.request.urlopen(f"{URL}/metrics", timeout=30).read().decode()
    read = lambda name: next(float(line.split()[1]) for line in text.splitlines() if line.startswith(f"llamacpp:{name} "))
    return read("requests_processing"), read("requests_deferred")


def level(callers):
    results, samples, stop, serial = [], [], time.time() + SECONDS, iter(range(10**6))

    def caller():
        while time.time() < stop:
            ask(next(serial), results)

    threads = [threading.Thread(target=caller) for _ in range(callers)]
    for t in threads:
        t.start()
    time.sleep(2)
    while time.time() < stop:
        samples.append(gauges())
        time.sleep(0.5)
    for t in threads:
        t.join()
    waits = sorted(r[1] for r in results)
    took = max(r[2] for r in results) - min(r[0] for r in results)
    return dict(callers=callers, requests=len(results), tokens_per_second=round(len(results) * TOKENS / took, 1),
                first_token_p50=round(statistics.median(waits), 2), first_token_p95=round(waits[int(len(waits) * .95) - 1 if len(waits) > 1 else 0], 2),
                running=round(statistics.mean(s[0] for s in samples), 1), waiting=round(statistics.mean(s[1] for s in samples), 1),
                begun=min(r[0] for r in results), ended=max(r[2] for r in results))


def trace(callers):
    """One line per request: start time and seconds until the first token."""
    stop = time.time() + SECONDS

    def caller(number):
        while time.time() < stop:
            mine = []
            ask(number, mine)
            print(json.dumps({"at": round(mine[0][0], 2), "first_token": round(mine[0][1], 2)}), flush=True)

    for number in range(callers):
        threading.Thread(target=caller, args=(number,)).start()


if __name__ == "__main__":
    ask(-1, [])  # warm up
    if sys.argv[4:] == ["trace"]:
        trace(LEVELS[0])
        sys.exit()
    for callers in LEVELS:
        print(json.dumps(level(callers)), flush=True)
