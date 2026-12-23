"""python lab.py [scenario...] : interrupt the worker in six ways and print what Postgres recorded.

Every scenario has its own Deployment and database, so they run side by side. All pods start on the old
node. `kubectl drain --pod-selector` then evicts one scenario's pod at the chosen moment.
"""
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OLD, NEW = "stacknoted-lab-worker", "stacknoted-lab-worker2"
MANIFEST = Path(__file__).with_name("worker.yaml").read_text(encoding="utf8")

# title, interrupt one second after this step (None: the worker crashes by itself), settings
SCENARIOS = {
    "memory": ("Checkpoints in memory, no refund key", "refund",
               {"CHECKPOINTS": "memory", "OPERATION_KEY": "off", "GRACEFUL": "off"}),
    "killed": ("Checkpoints in Postgres, SIGTERM ignored", "check_policy", {"GRACEFUL": "off"}),
    "drained": ("Checkpoints in Postgres, SIGTERM starts a drain", "check_policy", {}),
    "crash-no-key": ("Crash after the refund, no refund key", None,
                     {"CRASH_AFTER_REFUND": "ticket-1042", "OPERATION_KEY": "off"}),
    "crash-key": ("Crash after the refund, with a refund key", None, {"CRASH_AFTER_REFUND": "ticket-1042"}),
    "renamed": ("A release renames the next step", "check_policy", {}),
}


def k(*args, stdin=None):
    result = subprocess.run(["kubectl", *args], input=stdin, capture_output=True, text=True, encoding="utf8")
    if result.returncode:
        raise SystemExit(f"kubectl {' '.join(args)}\n{result.stderr}")
    return result.stdout.strip()


def sql(query, database="postgres"):
    return k("exec", "deploy/postgres", "--", "psql", "-U", "postgres", "-d", database, "-Atc", query)


def database(name):
    return "lab_" + name.replace("-", "_")


def deploy(name):
    sql(f"DROP DATABASE IF EXISTS {database(name)} WITH (FORCE)")
    sql(f"CREATE DATABASE {database(name)}")
    settings = "".join(f'\n            - {{name: {a}, value: "{b}"}}' for a, b in SCENARIOS[name][2].items())
    manifest = (MANIFEST.replace("agent-worker}", f"agent-{name}}}").replace("5432/agents", f"5432/{database(name)}")
                .replace("          env: &env", "          env: &env" + settings))
    if name == "renamed":  # stop the old pod before the new release starts
        manifest = manifest.replace("  replicas: 1", "  replicas: 1\n  strategy: {type: Recreate}")
    k("apply", "-f", "-", stdin=manifest)
    k("rollout", "status", f"deploy/agent-{name}", "--timeout=80s")


def when(condition, then, name, seconds=100):
    """Wait inside Postgres, so the next action starts within milliseconds of the condition."""
    sql(f"""DO $$ BEGIN
        FOR i IN 1..{seconds * 20} LOOP
            IF {condition} THEN {then}; RETURN; END IF;
            PERFORM pg_sleep(0.05);
        END LOOP;
        RAISE EXCEPTION '{name} timed out';
    END $$""", database(name))


def interrupt(name):
    title, after, _ = SCENARIOS[name]
    db = database(name)
    sql("INSERT INTO jobs (id, amount) VALUES ('ticket-1042', 40)", db)
    if after:
        when(f"EXISTS (SELECT FROM events WHERE step = '{after}')", "PERFORM pg_sleep(1)", name)  # now inside the next step
        if name == "renamed":
            k("set", "env", f"deploy/agent-{name}", "-c", "worker", "UPDATE_STEP=update_crm")
        else:
            k("drain", OLD, f"--pod-selector=app=agent-{name}", "--ignore-daemonsets", "--timeout=60s")
    when("EXISTS (SELECT FROM jobs WHERE status IN ('done', 'needs_review'))", "NULL", name)
    time.sleep(1)
    rows = sql(f"""SELECT rpad(round(extract(epoch FROM at - min(at) OVER ()) + 5)::text || ' s', 6) || rpad(CASE node
                   WHEN '{OLD}' THEN 'old' WHEN '{NEW}' THEN 'new' END, 5) || step FROM events ORDER BY at""", db)
    return (f"== {title}\n{rows}\njob: {sql('SELECT status FROM jobs', db)}, "
            f"refunds issued: {sql('SELECT count(*) FROM refunds', db)}\n")


names = sys.argv[1:] or list(SCENARIOS)
k("uncordon", OLD)
k("cordon", NEW)
k("delete", "deploy", "--ignore-not-found", "--wait", "--cascade=foreground", *[f"agent-{n}" for n in names])
with ThreadPoolExecutor() as pool:
    list(pool.map(deploy, names))
    k("uncordon", NEW)
    k("cordon", OLD)
    print("\n".join(pool.map(interrupt, names)))
k("uncordon", OLD)
