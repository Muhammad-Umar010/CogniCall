# PostgreSQL backup and restore

## Location

Default dump directory: `./backups` (gitignored). Override with `BACKUP_DIR`.

Credentials come from the environment / Docker container. They are not stored in this repository.

## Frequency and retention

Suggested production schedule: daily `pg_dump -Fc`. Retention: `BACKUP_RETENTION_DAYS` (default 14). Implement scheduling with Task Scheduler or cron; this repository does not invent a hosted scheduler.

## Backup

```bash
python scripts/ops/backup_postgres.py
```

Success is not `pg_dump` exit code 0 alone. The script lists the dump with `pg_restore -l` and requires `alembic_version` in the table of contents.

## Restore verification

Restore only into a disposable database (`cognicall_restore_verify` by default):

```bash
python scripts/ops/restore_postgres.py backups/<file>.dump
```

The script creates a throwaway database, restores, checks `tenants`, `users`, and `alembic_version`, then drops the verify database. It does not modify the production database.

## Production restore

1. Stop API workers.
2. Restore into a new database or restored volume.
3. Run `python scripts/ops/migrate_and_verify.py`.
4. Start services and run `python scripts/ops/smoke_test.py`.
