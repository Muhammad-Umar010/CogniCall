# Production operations

## Required vs optional configuration

Required in production/staging:

- `APP_ENV=production`
- `JWT_SECRET_KEY` unique, at least 32 characters
- `INTERNAL_API_KEY` at least 16 characters
- `DATABASE_URL` without the development password `cognicall_dev`
- `REDIS_URL`
- `CORS_ORIGINS` without `*`

Optional until the corresponding feature is enabled:

- Twilio / telephony
- Deepgram STT
- OpenAI LLM
- ElevenLabs TTS
- CRM OAuth
- billing providers

Startup fails closed when a required production secret is missing. Optional providers fail at the provider boundary, not at process start.

## Health and readiness

- `GET /health` is liveness only.
- `GET /ready` checks PostgreSQL and Redis. Dependency failure returns HTTP 503.
- `GET /metrics` exposes numeric counters only.

Never put secrets in health, readiness, metrics, or error bodies.

## Correlation

Clients send `X-Request-ID`. The API echoes it and forwards it to AI services on internal calls.

## Commands

```bash
python scripts/ops/production_check.py
python scripts/ops/smoke_test.py
python scripts/ops/migrate_and_verify.py
python scripts/ops/backup_postgres.py
python scripts/ops/restore_postgres.py backups/<file>.dump
```

See also:

- [BACKUP_RESTORE.md](./BACKUP_RESTORE.md)
- [DISASTER_RECOVERY.md](./DISASTER_RECOVERY.md)
- [ROLLBACK.md](./ROLLBACK.md)
