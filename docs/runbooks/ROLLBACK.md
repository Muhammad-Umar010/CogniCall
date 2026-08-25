# Rollback

A failed deployment must not keep reporting healthy if smoke tests fail.

## Application rollback

1. Stop the new rollout (`docker compose stop` / restore previous image tag).
2. Start the previous application version.
3. Confirm `/health` and `/ready`.
4. Run `python scripts/ops/smoke_test.py`.

## Database migrations

Do not automatically roll back Alembic revisions. Forward-only schema is the default.

If a migration is unsafe:

1. Stop the new application version.
2. Keep the database at the applied revision if the previous app can still read it.
3. If not, restore the last verified dump into a new database and cut over after verification.

Irreversible data migrations require a dump taken before deploy.
