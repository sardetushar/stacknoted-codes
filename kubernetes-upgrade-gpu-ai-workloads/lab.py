"""python lab.py [scenario...] : take a GPU node out of service in six ways and count what callers saw.

The nodes have no GPUs. Each scenario advertises its own pretend resource, example.com/gpu-<scenario>, so all
six can run side by side on the same two nodes and each has exactly the capacity its row describes.
"""
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OLD, NEW = "stacknoted-lab-worker", "stacknoted-lab-worker2"
HERE = Path(__file__).parent
NODE_WORK = 15  # seconds the old node is away
WATCH = 62  # seconds of traffic after the drain begins

# title, replicas, spare GPU on the new node, disruption budget, finish running requests
SCENARIOS = {
    "evict": ("One replica, spare GPU, plain drain", 1, True, False, True),
    "budget": ("One replica, spare GPU, budget of one", 1, True, True, True),
    "surge": ("One replica, spare GPU, rollout before the drain", 1, True, True, True),
    "nospare": ("One replica, no spare GPU", 1, False, False, True),
    "two": ("Two replicas, no spare GPU, budget of one", 2, False, True, True),
    "cut": ("Same, but the server exits at once on SIGTERM", 2, False, True, False),
}

def k(*args, stdin=None, check=True):
    result = subprocess.run(["kubectl", *args], input=stdin, capture_output=True, text=True, encoding="utf8")
    if check and result.returncode:
        raise SystemExit(f"kubectl {' '.join(args)}\n{result.stderr}")
    return (result.stdout + ("" if check else result.stderr)).strip()

def gpu(node, name, count):
    amount = f'{{"example.com/gpu-{name}": "{count}"}}'
    k("patch", "node", node, "--subresource=status", "--type=merge", "-p", f'{{"status": {{"capacity": {amount}, "allocatable": {amount}}}}}')

def deploy(name):
    _, replicas, spare, budget, finish = SCENARIOS[name]
    gpu(OLD, name, 1), gpu(NEW, name, replicas - 1)
    text = (HERE / "model.yaml").read_text(encoding="utf8") + ("---\n" + (HERE / "pdb.yaml").read_text(encoding="utf8") if budget else "")
    text = (text.replace("name: model}", f"name: model-{name}}}").replace("app: model}", f"app: model-{name}}}")
            .replace("replicas: 1", f"replicas: {replicas}").replace("example.com/gpu:", f"example.com/gpu-{name}:")
            .replace('FINISH_REQUESTS, value: "on"', f'FINISH_REQUESTS, value: "{"on" if finish else "off"}"'))
    k("apply", "-f", "-", stdin=text)
    k("rollout", "status", f"deploy/model-{name}", "--timeout=90s")
    if spare:
        gpu(NEW, name, 1)

def interrupt(name):
    begun, notes = time.time(), []
    pods = f"--pod-selector=app=model-{name}"
    if name == "surge":
        k("cordon", OLD)
        k("rollout", "restart", f"deploy/model-{name}")
        k("rollout", "status", f"deploy/model-{name}", "--timeout=80s")
        k("wait", "--for=delete", "pod", "-l", f"app=model-{name}", f"--field-selector=spec.nodeName={OLD}", "--timeout=40s", check=False)
        notes.append(f"rollout took {time.time() - begun:.0f} s")
    output = k("drain", OLD, pods, "--ignore-daemonsets", "--timeout=25s", check=False)
    refused = "Cannot evict pod" in output or "global timeout" in output
    notes.append("drain " + ("REFUSED: " + re.search(r"Cannot evict pod[^\n]*", output + "\nCannot evict pod").group(0) if refused else "finished"))
    if not SCENARIOS[name][2]:
        time.sleep(3)
        pending = k("get", "events", "--field-selector=reason=FailedScheduling", "-o", "jsonpath={range .items[*]}{.involvedObject.name} {.message}{\"\\n\"}{end}")
        notes += [line.split(" ", 1)[1].split(" no new claims")[0] for line in pending.splitlines() if line.startswith(f"model-{name}-")][-1:]
        time.sleep(max(0, NODE_WORK - (time.time() - begun)))
        k("uncordon", OLD)
    time.sleep(max(0, WATCH - (time.time() - begun)))
    return begun, notes

def report(name, begun, notes, lines):
    rows = sorted((float(at) - begun, kind, outcome) for at, service, kind, outcome in lines if service == f"model-{name}" and float(at) >= begun - (8 if kind == "long" else 1))
    failed = [at for at, kind, outcome in rows if kind == "short" and outcome in ("FAILED", "CUT")]
    short = [at for at, kind, _ in rows if kind == "short"]
    outage = 0
    if failed:
        after = [at for at in short if at > failed[-1]]
        outage = (after[0] if after else rows[-1][0]) - failed[0]

    print(f"== {SCENARIOS[name][0]}")
    for note in notes:
        print("  ", note)
    print(f"   short requests: {len(failed)} of {len(short)} failed, unavailable for {outage:.0f} s")
    long = [outcome for _, kind, outcome in rows if kind == "long"]
    print(f"   8 s answers: {long.count('CUT')} cut off midway, {long.count('FAILED')} never started, of {len(long)}")
    if SCENARIOS[name][1] == 2:
        old = [at for at, kind, outcome in rows if kind == "short" and outcome == OLD]
        print(f"   on one replica for about {max(b - a for a, b in zip(old, old[1:])):.0f} s")
    print("   served by:", " -> ".join(dict.fromkeys("nobody" if o in ("FAILED", "CUT") else "old" if o == OLD else "new" for _, kind, o in rows if kind == "short")), "\n")

names = sys.argv[1:] or list(SCENARIOS)
k("uncordon", OLD, NEW)
k("delete", "deploy,svc,pdb", "--ignore-not-found", "--cascade=foreground", *[f"model-{n}" for n in names])
k("delete", "pod", "probe", "--ignore-not-found", "--grace-period=0", "--force", check=False)
k("apply", "-f", "-", stdin=k("create", "configmap", "lab-code", f"--from-file={HERE / 'model_server.py'}", f"--from-file={HERE / 'probe.py'}", "-o", "yaml", "--dry-run=client"))
with ThreadPoolExecutor() as pool:
    list(pool.map(deploy, names))
    k("apply", "-f", "-", stdin=f"""
apiVersion: v1
kind: Pod
metadata: {{name: probe}}
spec:
  nodeName: stacknoted-lab-control-plane
  containers:
    - name: probe
      image: python:3.13-slim
      command: [python, /code/probe.py, {", ".join(f"model-{n}" for n in names)}]
      volumeMounts: [{{name: code, mountPath: /code}}]
  volumes: [{{name: code, configMap: {{name: lab-code}}}}]
""")
    k("wait", "--for=condition=Ready", "pod/probe", "--timeout=60s")
    time.sleep(4)
    results = list(pool.map(interrupt, names))
lines = [line.split() for line in k("logs", "probe").splitlines()]
for name, (begun, notes) in zip(names, results):
    report(name, begun, notes, lines)
k("delete", "pod", "probe", "--grace-period=0", "--force", check=False)
k("uncordon", OLD, NEW)
