"""Restore a dump into a disposable database and verify schema objects."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

CONTAINER = os.environ.get("POSTGRES_CONTAINER", "cognicall-postgres")
USER = os.environ.get("POSTGRES_USER", "cognicall")
VERIFY_DB = os.environ.get("RESTORE_VERIFY_DB", "cognicall_restore_verify")


def _exec(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "exec", CONTAINER, *args], check=check)


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: restore_postgres.py <dump-file>")
        return 2
    dump = Path(sys.argv[1])
    if not dump.exists():
        print("FAIL dump not found", dump)
        return 1
    _exec("psql", "-U", USER, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {VERIFY_DB}")
    _exec("psql", "-U", USER, "-d", "postgres", "-c", f"CREATE DATABASE {VERIFY_DB}")
    restored = subprocess.run(
        ["docker", "exec", "-i", CONTAINER, "pg_restore", "-U", USER, "-d", VERIFY_DB, "--no-owner"],
        input=dump.read_bytes(),
    )
    if restored.returncode != 0:
        print("FAIL pg_restore exited", restored.returncode)
        return 1
    tables = subprocess.run(
        [
            "docker",
            "exec",
            CONTAINER,
            "psql",
            "-U",
            USER,
            "-d",
            VERIFY_DB,
            "-tAc",
            "select tablename from pg_tables where schemaname='public' order by 1",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    names = {line.strip() for line in tables.stdout.splitlines() if line.strip()}
    required = {"tenants", "users", "alembic_version"}
    missing = required - names
    if missing:
        print("FAIL restored database missing tables", missing)
        return 1
    print("restore verified against disposable database", VERIFY_DB)
    print("tables include", ", ".join(sorted(required)))
    _exec("psql", "-U", USER, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {VERIFY_DB}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
