# Ask a sandbox seven harmless questions

Companion code for the StackNoted guide "AI agent sandbox: Docker, gVisor or microVM, and what each one blocks".

- `probe.py` checks a demo key, two folders and two demo servers.
- `levels.py` runs it as a plain process, in Docker, or under gVisor.
- `gate.py` is a demo proxy that allows one server. It handles plain HTTP only.
- `gvisor_lab.sh` runs the gVisor check in a temporary Docker, so your own Docker settings don't change.

Run on December 24, 2026 on Windows 11 with Python 3.14.7, Docker Desktop (engine 29.8.1) and gVisor release-20261224.0. The results are in `output.txt`. No microVM was tested.

```sh
python levels.py

docker pull python:3.14-slim
python levels.py --docker

python -m pip install -r requirements.txt
python -m pytest -q      # the container tests are skipped if Docker isn't running
```

For gVisor, download `gvisor.tar.zstd` and its checksum from the [official install page](https://gvisor.dev/docs/user_guide/install/), check it, then:

```sh
sh gvisor_lab.sh /full/path/to/that/folder
```

That script starts a privileged container for the temporary Docker. Use it on a test machine, and never give an agent a container like that.

The container checks use `host.docker.internal`, which Docker Desktop provides. On Linux you need to add it yourself. The probe only touches files and servers that `levels.py` creates for it.

Read the full guide: https://stacknoted.com/blog/ai-agent-sandbox-docker-gvisor-microvm/
