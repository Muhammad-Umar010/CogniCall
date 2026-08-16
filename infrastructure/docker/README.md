# Docker infrastructure assets
# Used for local and CI Docker builds

## Images
- `backend/Dockerfile` — FastAPI API (dev + prod stages)
- `ai-services/Dockerfile` — AI voice processing service
- `apps/web/Dockerfile` — Next.js frontend

## Compose Files
- `docker-compose.yml` — Base stack (postgres, redis, backend, ai-services, web)
- `docker-compose.dev.yml` — Hot reload overrides
- `docker-compose.prod.yml` — Production replicas and resource limits
- `docker-compose.nginx.yml` — Reverse proxy layer
