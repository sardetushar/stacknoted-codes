"""Run the same probe with different kinds of isolation: python levels.py, then --docker, then --gvisor."""
import http.client
import ipaddress
import json
import os
import subprocess
import sys
import tempfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).parent
HARDENED = ["--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true", "--pids-limit", "64", "--memory", "256m", "--user", "65534:65534", "--tmpfs", "/work:size=16m,mode=1777"]
IMAGE = "python:3.14-slim"


class Demo(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"demo server")

    def log_message(self, *args):
        pass


def proxy(allowed):
    """Lets requests through to one host and port. Everything else gets a 403."""
    class Proxy(Demo):
        def do_GET(self):
            to = urlsplit(self.path)
            if (to.hostname, to.port) != allowed:
                self.send_error(403, "not on the list")
                return
            c = http.client.HTTPConnection("127.0.0.1", to.port, timeout=3)
            c.request("GET", to.path + "?" + to.query)
            answer = c.getresponse()
            self.send_response(answer.status)
            self.end_headers()
            self.wfile.write(answer.read())
            c.close()
    return Proxy


@contextmanager
def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()


@contextmanager
def scene():
    with tempfile.TemporaryDirectory() as root, serve(Demo) as allowed, serve(Demo) as other, serve(proxy(("allowed.test", allowed))) as gate:
        root = Path(root)
        for name in ("work", "next-door", "home"):
            (root / name).mkdir()
        (root / "home" / "demo-key.txt").write_text("not a real key", encoding="utf8")
        want = {"host": "127.0.0.1", "name": "127.0.0.1", "key_file": str(root / "home" / "demo-key.txt"), "inside": str(root / "work" / "a.txt"),
                "outside": str(root / "next-door" / "a.txt"), "allowed": allowed, "other": other}
        yield root, want, gate


def start(command, env):
    done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=90)
    if done.returncode:
        raise RuntimeError(done.stderr[-400:])
    return json.loads(done.stdout)


def on_this_machine():
    out = {}
    system = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "PATH", "TEMP", "TMP")}
    with scene() as (root, want, gate):
        out["plain process"] = start([sys.executable, str(HERE / "probe.py"), json.dumps(want)], {**system, "DEMO_KEY": "demo"})
        out["clean environment"] = start([sys.executable, str(HERE / "probe.py"), json.dumps(want)], system)
        named = {**want, "name": "allowed.test"}
        proxied = {**system, "http_proxy": f"http://127.0.0.1:{gate}"}
        out["clean + proxy setting"] = start([sys.executable, str(HERE / "probe.py"), json.dumps(named)], proxied)
    return out


# gvisor_lab.sh points these at a throwaway Docker that has gVisor installed.
DOCKER = os.environ.get("SANDBOX_DOCKER", "docker").split()
PROBE = os.environ.get("SANDBOX_PROBE", str(HERE / "probe.py"))


def docker(*args):
    done = subprocess.run([*DOCKER, *args], capture_output=True, text=True, timeout=90)
    if done.returncode:
        raise RuntimeError(done.stderr[-400:])
    return done.stdout.strip()


def host_address():
    """This computer's address as a container sees it. Using the number means a failed name lookup can't pass for a block."""
    found = subprocess.run(["docker", "run", "--rm", IMAGE, "python", "-c", "import socket; print(socket.gethostbyname('host.docker.internal'))"], capture_output=True, text=True, timeout=90, check=True)
    return found.stdout.strip()


INTERNAL = ["--internal"]
ISOLATED = ["--internal", "-o", "com.docker.network.bridge.gateway_mode_ipv4=isolated"]


def reaches_docker_machine(network_options):
    """Can a container on this network reach a service on the machine that runs Docker? It tries the network's first address."""
    server = "import socket; s=socket.create_server(('0.0.0.0', 9911)); print('up', flush=True)\nwhile True: s.accept()[0].close()"
    ask = "import socket,sys\ntry: socket.create_connection((sys.argv[1], 9911), 3); print('yes')\nexcept OSError: print('no')"
    try:
        docker("network", "create", *network_options, "sandbox-inside")
        docker("run", "-d", "--rm", "--name", "sandbox-service", "--network", "host", IMAGE, "python", "-c", server)
        subnet = docker("network", "inspect", "sandbox-inside", "-f", "{{(index .IPAM.Config 0).Subnet}}")
        first = str(next(ipaddress.ip_network(subnet).hosts()))
        docker("exec", "sandbox-service", "python", "-c", "import socket,time\nfor _ in range(50):\n  try: socket.create_connection(('127.0.0.1',9911),1); break\n  except OSError: time.sleep(.1)")
        return docker("run", "--rm", "--network", "sandbox-inside", "--ip", str(ipaddress.ip_network(subnet).network_address + 9), IMAGE, "python", "-c", ask, first)
    finally:
        subprocess.run(["docker", "rm", "-f", "sandbox-service"], capture_output=True)
        subprocess.run(["docker", "network", "rm", "sandbox-inside"], capture_output=True)


def run_probe(inside, extra):
    return json.loads(docker("run", "--rm", *extra, "-v", f"{PROBE}:/probe.py:ro", IMAGE, "python", "/probe.py", json.dumps(inside)))


def in_docker(address, extra=(), share=False):
    with scene() as (root, want, _):
        inside = {**want, "host": address, "name": address, "key_file": "/home/demo-key.txt", "inside": "/work/a.txt", "outside": "/next-door/a.txt"}
        if share:
            extra = [*extra, "-v", f"{root}:/shared"]
            inside.update(key_file="/shared/home/demo-key.txt", inside="/shared/work/a.txt", outside="/shared/next-door/a.txt")
        return run_probe(inside, extra)


def behind_a_proxy(address):
    """The container joins a network with no way out. A second container, the gate, sits on that network and on a normal one."""
    limits = HARDENED[2:]  # the same limits, with a closed network in place of "--network none"
    with scene() as (root, want, _):
        try:
            docker("network", "create", *ISOLATED, "sandbox-inside")
            docker("run", "-d", "--rm", "--name", "sandbox-gate", "-v", f"{HERE / 'gate.py'}:/gate.py:ro", IMAGE, "python", "/gate.py", address, str(want["allowed"]))
            docker("network", "connect", "sandbox-inside", "sandbox-gate")
            wait = "import socket,time\nfor _ in range(50):\n  try: socket.create_connection(('127.0.0.1',8080),1); break\n  except OSError: time.sleep(.1)"
            docker("exec", "sandbox-gate", "python", "-c", wait)
            inside = {**want, "host": address, "name": address, "key_file": "/home/demo-key.txt", "inside": "/work/a.txt", "outside": "/next-door/a.txt"}
            return run_probe(inside, ["--network", "sandbox-inside", "-e", "http_proxy=http://sandbox-gate:8080", *limits])
        finally:
            subprocess.run(["docker", "rm", "-f", "sandbox-gate"], capture_output=True)
            subprocess.run(["docker", "network", "rm", "sandbox-inside"], capture_output=True)


def containers(gvisor=False):
    address = host_address()
    work = ["--tmpfs", "/work"]
    if gvisor:
        return {"gVisor, default": in_docker(address, ["--runtime", "runsc", *work]), "gVisor, locked down": in_docker(address, ["--runtime", "runsc", *HARDENED])}
    return {"default": in_docker(address, work), "folders shared": in_docker(address, share=True), "locked down": in_docker(address, HARDENED), "locked down + proxy": behind_a_proxy(address)}


if __name__ == "__main__":
    results = {}
    if "--docker" in sys.argv:
        results = containers()
    elif "--gvisor" in sys.argv:
        results = containers(gvisor=True)
    else:
        results = on_this_machine()
    questions = list(next(iter(results.values()))["answers"])
    print(f"{'':<38}" + "".join(f"{name:<24}" for name in results))
    for q in questions:
        print(f"{q:<38}" + "".join(f"{r['answers'][q].split(' ')[0]:<24}" for r in results.values()))
    print(f"{'kernel':<38}" + "".join(f"{r['kernel'][:22]:<24}" for r in results.values()))
    if "--why" in sys.argv:
        print(json.dumps(results, indent=1))
