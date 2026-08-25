"""PostgreSQL backup using docker exec. Credentials come from the environment, not this repo."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

CONTAINER = os.environ.get("POSTGRES_CONTAINER", "cognicall-postgres")
USER = os.environ.get("POSTGRES_USER", "cognicall")
DB = os.environ.get("POSTGRES_DB", "cognicall")
BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", "backups"))


def main() -> int:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = BACKUP_DIR / f"cognicall-{stamp}.dump"
    with dest.open("wb") as handle:
        completed = subprocess.run(
            ["docker", "exec", CONTAINER, "pg_dump", "-U", USER, "-Fc", DB],
            stdout=handle,
        )
    if completed.returncode != 0:
        dest.unlink(missing_ok=True)
        print("FAIL pg_dump exited", completed.returncode)
        return 1
    listed = subprocess.run(
        ["docker", "exec", "-i", CONTAINER, "pg_restore", "-l"],
        input=dest.read_bytes(),
        capture_output=True,
    )
    listing = (listed.stdout or b"").decode("utf-8", errors="replace")
    if listed.returncode != 0 or "alembic_version" not in listing:
        print("FAIL backup verification: pg_restore -l did not list alembic_version")
        print(listing[:1000])
        return 1
    print("backup written", dest)
    print("backup verified: alembic_version present in TOC")
    return 0


if __name__ == "__main__":
    sys.exit(main())
