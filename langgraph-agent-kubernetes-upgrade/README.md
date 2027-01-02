# LangGraph agent state through a Kubernetes upgrade

Six interruptions of a LangGraph worker, with every step, resume and refund recorded in Postgres. All data is made up. No model or payment service is called.

## Run the release test (no cluster needed)

    pip install -r requirements.txt pytest==9.0.2
    python -m pytest test_release.py

## Run the cluster test

You need Docker, kind (tested with 0.33.0), kubectl and Python 3.10 or newer. Use a test cluster: the script cordons and drains nodes.

    kind create cluster --name stacknoted-lab --config kind.yaml
    docker build -t agent-worker:2 .
    kind load docker-image agent-worker:2 --name stacknoted-lab
    kubectl apply -f postgres.yaml
    kubectl rollout status deploy/postgres
    python lab.py
    kind delete cluster --name stacknoted-lab

The six cases run side by side in about 90 seconds. `python lab.py drained crash-key` runs only those two.

Tested on 23 December 2026 with LangGraph 1.3.6, Python 3.13 and nodes on Kubernetes 1.35.8 and 1.36.4. `postgres.yaml` uses a throwaway password and has no storage. Don't use it outside this test.

Read the full guide: https://stacknoted.com/blog/langgraph-agent-kubernetes-upgrade/
