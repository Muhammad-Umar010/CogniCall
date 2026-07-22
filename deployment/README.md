# CogniCall Deployment

Deployment configurations for Kubernetes, nginx, and production environments.

## Kubernetes

```bash
# Development
kubectl apply -k deployment/kubernetes/overlays/dev

# Staging
kubectl apply -k deployment/kubernetes/overlays/staging

# Production
kubectl apply -k deployment/kubernetes/overlays/production
```

## Docker Compose (Production)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Services

| Service | Port | Replicas (prod) |
|---------|------|-----------------|
| web | 3000 | 2 |
| backend | 8000 | 2 |
| ai-services | 8001 | 2 |
| postgres | 5432 | 1 |
| redis | 6379 | 1 |
