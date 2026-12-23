"""python scale_test.py : hold 12 callers for 90 s and record when the second replica is asked for, ready and useful."""
import json
import statistics
import subprocess
import time
from datetime import datetime
from pathlib import Path

from run_levels import HERE, k

CALLERS, SECONDS = 12, 90


def seen(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


k("delete", "pod", "load", "--ignore-not-found", "--grace-period=0", "--force")
k("apply", "-f", "-", stdin=k("create", "configmap", "load-code", f"--from-file={HERE / 'load.py'}", "-o", "yaml", "--dry-run=client"))
k("apply", "-f", "-", stdin=f"""
apiVersion: v1
kind: Pod
metadata: {{name: load}}
spec:
  restartPolicy: Never
  nodeName: stacknoted-lab-control-plane
  containers:
    - name: load
      image: python:3.13-slim
      command: [python, /code/load.py, "http://llm:8080", "{CALLERS}", "{SECONDS}", trace]
      volumeMounts: [{{name: code, mountPath: /code}}]
  volumes: [{{name: code, configMap: {{name: load-code}}}}]
""")
k("wait", "--for=jsonpath={.status.phase}=Succeeded", "pod/load", "--timeout=200s")
rows = sorted((json.loads(line) for line in k("logs", "load").splitlines()), key=lambda r: r["at"])
begun = rows[0]["at"]
pods = sorted(json.loads(k("get", "pods", "-l", "app=llm", "-o", "json"))["items"], key=lambda p: p["metadata"]["creationTimestamp"])
print("replicas at the end:", len(pods))
if len(pods) > 1:
    ready = next(c for c in pods[1]["status"]["conditions"] if c["type"] == "Ready")
    print(f"second pod created after {seen(pods[1]['metadata']['creationTimestamp']) - begun:.0f} s, ready after {seen(ready['lastTransitionTime']) - begun:.0f} s")
    cut = seen(ready["lastTransitionTime"])
    before = [r["first_token"] for r in rows if begun + 5 < r["at"] < cut - 5]
    after = [r["first_token"] for r in rows if r["at"] > cut + 10]
    print(f"median wait for the first token: {statistics.median(before):.1f} s before ({len(before)} requests), {statistics.median(after):.1f} s after ({len(after)} requests)")
