# Drain a GPU node without taking the model offline

Takes a node away from a stand-in model server in six ways and counts failed requests. No GPU is needed: the script gives each node a pretend resource, `example.com/gpu-<case>`.

You need Docker, kind (tested with 0.33.0), kubectl and Python 3.10 or newer. Use a test cluster: the script changes node status, cordons and drains.

    kind create cluster --name stacknoted-lab --config kind.yaml
    python lab.py
    kind delete cluster --name stacknoted-lab

The six cases run side by side in about two and a half minutes. `python lab.py evict surge` runs only those two.

Tested on 23 December 2026 with nodes on Kubernetes 1.35.8 and 1.36.4. The times depend on the 20-second pretend load, so they say nothing about a real model.

Read the full guide: https://stacknoted.com/blog/kubernetes-upgrade-gpu-ai-workloads/
