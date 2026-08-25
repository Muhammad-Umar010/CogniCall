# Disaster recovery

This runbook describes recovery procedures. Failover is not claimed as tested unless a test was actually executed.

## Backend container crash

1. Docker restart policy brings the API back.
2. Confirm `GET /health` then `GET /ready`.
3. Campaign, execution, and customer workers start with the API process and resume durable PostgreSQL work. Redis locks expire (campaign lock TTL is short) so stale locks do not block work permanently.

## AI service crash

1. Restart the AI container.
2. Voice sessions stored only in Redis are ephemeral and fail honestly if the session is gone.
3. Workflows and campaign state remain in PostgreSQL.

## Redis unavailable

1. Readiness fails (`redis: unhealthy`).
2. Restart Redis.
3. The API recreates the Redis client after a failed ping.
4. Durable work remains in PostgreSQL. Campaign inflight sets and voice session cache are ephemeral.

## PostgreSQL unavailable

1. Readiness fails (`postgres: unhealthy`).
2. Restore from a verified dump into a non-production verify database first.
3. Point `DATABASE_URL` at the restored database.
4. Run Alembic verification, then smoke tests.

## Complete server loss

Restore:

1. Application image / git checkout of the known version
2. Docker Compose files
3. Environment/secrets from the secret store (not git)
4. Latest verified database dump
5. Alembic head check
6. Smoke tests

Do not claim a full-server restore was tested unless it was performed on a disposable host.
