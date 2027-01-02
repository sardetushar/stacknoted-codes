# Running an LLM on Kubernetes: load test, scaling and cost

- `cost.py`: cost per million tokens and conversations per GPU. Needs only Python: `python cost.py`
- `cpu-lab.yaml`, `load.py`, `run_levels.py`: load test of a small real model on CPU
- `keda.yaml`, `scale_test.py`: add a replica when requests wait
- `vllm-gpu.yaml`: one vLLM server on one GPU. Checked with a server-side dry run only. Not run on a GPU.

## Run the load and scaling tests

You need Docker with about 4 GB of free memory, kind (tested with 0.33.0), kubectl and Python 3.10 or newer.

    kind create cluster --name stacknoted-lab --config kind.yaml
    curl -L -o qwen3-0.6b-q8_0.gguf https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf
    docker exec stacknoted-lab-worker mkdir -p /models
    docker exec stacknoted-lab-worker2 mkdir -p /models
    docker cp qwen3-0.6b-q8_0.gguf stacknoted-lab-worker:/models/
    docker cp qwen3-0.6b-q8_0.gguf stacknoted-lab-worker2:/models/
    kubectl apply -f cpu-lab.yaml
    kubectl rollout status deploy/llm
    python run_levels.py

    kubectl apply --server-side -f https://github.com/kedacore/keda/releases/download/v2.21.2/keda-2.21.2.yaml
    kubectl -n keda wait --for=condition=Available deploy --all --timeout=120s
    kubectl apply -f keda.yaml
    python scale_test.py
    kind delete cluster --name stacknoted-lab

Model file SHA-256: 9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031. Qwen3 is published under Apache 2.0.

Tested on 23 December 2026 with llama.cpp in the container image pinned in `cpu-lab.yaml`, KEDA 2.21.2 and nodes on Kubernetes 1.35.8 and 1.36.4.

Read the full guide: https://stacknoted.com/blog/run-llm-kubernetes-gpu-scaling-cost/
