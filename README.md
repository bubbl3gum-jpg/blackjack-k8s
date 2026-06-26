# Blackjack on Kubernetes

A playable blackjack game written in Python (Flask), containerized with Docker and
deployed on a self-managed **MicroK8s** cluster. The whole deployment is defined as
declarative YAML manifests — built to learn container orchestration hands-on.

## Architecture

```
            ┌─────────────────────────────────────────────┐
   client ──┤ nginx Ingress (sticky sessions via cookie)   │
            └───────────────────┬─────────────────────────┘
                                │
                  ClusterIP Service  (port 80 → 5000)
                                │
            ┌───────────────────┴─────────────────────────┐
            │ Deployment: blackjack-dealer                 │
            │   image localhost:32000/blackjack-dealer:v4  │
            │   liveness & readiness probes on /health     │
            └───────────────────┬─────────────────────────┘
                                │  scaled by
                  HorizontalPodAutoscaler (1 → 10 replicas, target 80% CPU)
```

- **Deployment** — runs the Flask app with CPU/memory requests & limits and HTTP
  liveness/readiness probes on `/health`.
- **Service** — a `ClusterIP` that maps port `80` to the container's port `5000`.
- **Ingress** — nginx with **sticky sessions** (cookie affinity) so a player stays
  pinned to the same pod for the duration of their game.
- **HPA** — autoscales the dealer from 1 to 10 replicas based on CPU utilization.

## Endpoints

| Route        | Purpose                          |
|--------------|----------------------------------|
| `/`          | Game UI                          |
| `/play`      | Game session entry               |
| `/api/deal`  | Start a hand                     |
| `/api/hit`   | Draw a card                      |
| `/api/stand` | Stand / resolve the dealer       |
| `/health`    | Liveness & readiness probe       |

## Run locally with Docker

```bash
docker build -t blackjack-dealer:dev .
docker run -p 5000:5000 blackjack-dealer:dev
# open http://localhost:5000
```

## Deploy on MicroK8s

```bash
# enable the add-ons used by this project
microk8s enable registry ingress

# build and push to the cluster's built-in registry (localhost:32000)
docker build -t localhost:32000/blackjack-dealer:v4 .
docker push localhost:32000/blackjack-dealer:v4

# apply the manifests
microk8s kubectl apply -f k8s-manifests/

# check it came up
microk8s kubectl get pods,svc,hpa,ingress
```

## Repository layout

```
blackjack.py             Flask game server
Dockerfile               python:3.11-alpine image
k8s-manifests/
  deployment.yaml        Deployment + probes + resource limits
  service.yaml           ClusterIP service
  ingress.yaml           nginx ingress with sticky sessions
  hpa.yaml               HorizontalPodAutoscaler
```
