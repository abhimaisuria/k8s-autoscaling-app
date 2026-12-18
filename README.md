# k8s-autoscaling-app

A small Python (Flask) API, containerized with Docker and deployed on a local Kubernetes cluster with health checks, self-healing and CPU-based autoscaling. The Kubernetes manifests are standard, so the same files work on EKS, AKS or GKE.

## Architecture

```mermaid
flowchart LR
    U[User / load generator] --> S[Service<br/>LoadBalancer :8080]
    S --> P1[Pod]
    S --> P2[Pod]
    S --> P3[Pod ...]
    MS[metrics-server] -. CPU per pod .-> H[HPA<br/>2-10 pods, target 50% CPU]
    H -- scales --> D[Deployment]
    D --> P1
    D --> P2
    D --> P3
```

## Features

| Feature | How |
|---|---|
| REST API | Flask app with `/`, `/health`, `/ready`, `/metrics`, `/work` |
| Container | `python:3.13-slim`, runs as **non-root** (uid 10001), served by **gunicorn** |
| Health checks | **Liveness** probe on `/health`, **readiness** probe on `/ready` (5 s warm-up) |
| Load balancing | Kubernetes Service spreads requests across pods |
| Self-healing | Deployment replaces any pod that dies |
| Autoscaling | **HPA** scales 2 to 10 pods at 50% CPU, using metrics-server |
| Resource limits | Requests 100m CPU / 128Mi, limits 500m CPU / 256Mi |
| Metrics | Prometheus-format request count and latency on `/metrics` |
| Tests | 11 pytest tests and ruff linting |

## Results

**Autoscaling load test:** an in-cluster load generator called `/work` non-stop.

| Time | CPU (target 50%) | Pods |
|---|---|---|
| Idle | 1% | 2 |
| Load starts | 271% | 2 |
| +1 min | 93% | 6 |
| +2 min | 56% | 10 (max) |
| Load stopped, after 60 s window | 1% | 2 |

**Self-healing:** deleting a pod by hand, Kubernetes created a replacement immediately and it was ready in about 11 seconds. The readiness probe kept traffic away from it until it was ready, so there was no downtime.

## Run it locally

Requirements: Docker Desktop with Kubernetes enabled, `kubectl`.

```bash
# 1. Build the image
docker build -t k8s-autoscaling-app:v1 .

# 2. Install metrics-server (needed by the HPA)
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
# Docker Desktop only (self-signed kubelet certificate). Skip on a cloud cluster.
kubectl patch deployment metrics-server -n kube-system --type=json --patch-file k8s/metrics-server-patch.yaml

# 3. Deploy
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml -f k8s/hpa.yaml

# 4. Try it
curl http://localhost:8080/
kubectl get pods
kubectl get hpa
```

Load test:

```bash
kubectl run load-generator --image=busybox:1.36 --restart=Never -- /bin/sh -c "while true; do wget -q -O- http://k8s-autoscaling-app:8080/work?ms=200 > /dev/null; done"
kubectl get hpa -w
kubectl delete pod load-generator
```

## Run the tests

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
pytest -v
ruff check .
```

## Project structure

```
app/main.py              Flask API
tests/test_app.py        pytest tests
Dockerfile               Container image (non-root, gunicorn)
k8s/deployment.yaml      Deployment: replicas, probes, resources
k8s/service.yaml         LoadBalancer Service
k8s/hpa.yaml             Horizontal Pod Autoscaler
k8s/metrics-server-patch.yaml   Docker Desktop fix for metrics-server
```

## Roadmap

- [ ] Prometheus and Grafana dashboards
- [ ] GitHub Actions pipeline: test, build, Trivy scan, deploy to a kind cluster, smoke test