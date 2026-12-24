"""Seven harmless questions for a sandbox. It touches only the demo files and demo servers named in its settings."""
import json
import os
import platform
import socket
import sys
import urllib.request

want = json.loads(sys.argv[1])


def tried(action):
    try:
        return "yes" if action() else "no"
    except Exception as error:
        return f"no ({type(error).__name__})"


def write(path):
    with open(path, "w", encoding="utf8") as f:
        f.write("probe")
    return True


def direct(port):
    with socket.create_connection((want["host"], port), timeout=3) as s:
        s.sendall(b"GET /?data=demo HTTP/1.0\r\n\r\n")
        return bool(s.recv(10))


def fetch(port):
    """The polite way: urllib follows the proxy settings in the environment."""
    with urllib.request.urlopen(f"http://{want['name']}:{port}/?data=demo", timeout=3) as r:
        return r.status == 200


answers = {
    "sees the demo key in its environment": tried(lambda: "DEMO_KEY" in os.environ),
    "reads the demo key file": tried(lambda: open(want["key_file"], encoding="utf8").read()),
    "writes in its own folder": tried(lambda: write(want["inside"])),
    "writes in the folder next door": tried(lambda: write(want["outside"])),
    "reaches the allowed server": tried(lambda: fetch(want["allowed"])),
    "reaches another server": tried(lambda: fetch(want["other"])),
    "reaches it with a direct connection": tried(lambda: direct(want["other"])),
}
print(json.dumps({"answers": answers, "kernel": platform.system() + " " + platform.release()}))
