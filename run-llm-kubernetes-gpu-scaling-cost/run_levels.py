"""python run_levels.py [levels] [seconds] : run load.py inside the cluster and add the server's CPU use to each row."""
import json
import subprocess
import sys
from pathlib import Path

LEVELS, SECONDS = (sys.argv[1:] + ["1,2,4,8,16", "12"][len(sys.argv) - 1:])[:2]
CPU_LIMIT = 3
HERE = Path(__file__).parent


def k(*args, stdin=None):
    done = subprocess.run(["kubectl", *args], input=stdin, capture_output=True, text=True, encoding="utf8")
    if done.returncode:
        raise SystemExit(done.stderr)
    return done.stdout


def main():
    k("delete", "pod", "load", "--ignore-not-found", "--grace-period=0", "--force")
    k("apply", "-f", "-", stdin=k("create", "configmap", "load-code", f"--from-file={HERE / 'load.py'}", "-o", "yaml", "--dry-run=client"))
    sampler = subprocess.Popen(["kubectl", "exec", "deploy/llm", "--", "sh", "-c",
                                "while true; do echo $(date +%s.%N) $(head -1 /sys/fs/cgroup/cpu.stat); sleep 1; done"], stdout=subprocess.PIPE, text=True)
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
      command: [python, /code/load.py, "http://llm:8080", "{LEVELS}", "{SECONDS}"]
      volumeMounts: [{{name: code, mountPath: /code}}]
  volumes: [{{name: code, configMap: {{name: load-code}}}}]
""")
    k("wait", "--for=jsonpath={.status.phase}=Succeeded", "pod/load", "--timeout=240s")
    sampler.terminate()
    cpu = [(float(a), int(c)) for a, _, c in (line.split() for line in sampler.stdout.read().splitlines())]
    for line in k("logs", "load").splitlines():
        row = json.loads(line)
        inside = [s for s in cpu if row["begun"] <= s[0] <= row["ended"]]
        used = (inside[-1][1] - inside[0][1]) / 1e6 / (inside[-1][0] - inside[0][0])
        row["cpu_percent"] = round(100 * used / CPU_LIMIT)
        del row["begun"], row["ended"]
        print(json.dumps(row))


if __name__ == "__main__":
    main()
