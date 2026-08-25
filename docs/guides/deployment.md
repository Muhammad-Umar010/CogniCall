# Deployment Guide

## Local Development

```bash
cp .env.example .env
docker compose up -d postgres redis
cd backend && pip install -r requirements-dev.txt && alembic upgrade head
cd ../apps/web && npm install
npm run dev  # from root
```

## Docker (Full Stack)

```bash
docker compose up --build
```

## Production

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
python scripts/ops/migrate_and_verify.py
python scripts/ops/smoke_test.py
```

Runbooks:

- `docs/runbooks/PRODUCTION.md`
- `docs/runbooks/BACKUP_RESTORE.md`
- `docs/runbooks/DISASTER_RECOVERY.md`
- `docs/runbooks/ROLLBACK.md`


## Kubernetes

```bash
kubectl apply -k deployment/kubernetes/overlays/production
```

## Environment Variables

See `.env.example` for the complete list. Critical production variables:

- `JWT_SECRET_KEY` — Strong random secret
- `DATABASE_URL` — Production PostgreSQL connection
- `REDIS_URL` — Production Redis connection
- `PAYMENT_PROVIDER` — Active payment gateway
- AI provider API keys (OpenAI, ElevenLabs, Deepgram)

## CI/CD

GitHub Actions workflows:
- `ci.yml` — Lint and test on every PR
- `deploy.yml` — Build and deploy on merge to main
- `db-migrate.yml` — Manual database migration trigger
