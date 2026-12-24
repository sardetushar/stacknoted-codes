#!/bin/sh
# Runs the probe under gVisor in a throwaway Docker, so your own Docker settings don't change.
# The throwaway Docker is a privileged container. Use it on a test machine, never for an agent.
# Usage: sh gvisor_lab.sh /full/path/to/folder-with-gvisor.tar.zstd [python]
set -e
export MSYS_NO_PATHCONV=1
files=$1; python=${2:-python}; image=python:3.14-slim
clean() { docker rm -f -v sandbox-lab >/dev/null 2>&1 || true; docker volume rm sandbox-gvisor >/dev/null 2>&1 || true; }
trap clean EXIT
clean
docker volume create sandbox-gvisor >/dev/null
docker run --rm -v "$files:/in:ro" -v sandbox-gvisor:/gv $image python -c "import tarfile; tarfile.open('/in/gvisor.tar.zstd').extractall('/gv', filter='tar')"
docker run -d --privileged --name sandbox-lab -v sandbox-gvisor:/gv docker:29-dind dockerd --add-runtime runsc=/gv/runsc >/dev/null
for i in $(seq 40); do docker exec sandbox-lab docker info >/dev/null 2>&1 && break; sleep 1; done
docker exec sandbox-lab /gv/runsc --version
docker save $image | docker exec -i sandbox-lab docker load
docker exec -i sandbox-lab sh -c 'cat > /probe.py' < probe.py
export SANDBOX_DOCKER="docker exec sandbox-lab docker" SANDBOX_PROBE=/probe.py
"$python" levels.py --gvisor
