"""Check DB connectivity, current Alembic revision, upgrade, and verify head."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"


def _python() -> list[str]:
    return ["py", "-3"] if shutil.which("py") else [sys.executable]


def _run(args: list[str]) -> str:
    completed = subprocess.run(args, cwd=BACKEND, check=True, capture_output=True, text=True)
    return (completed.stdout or "") + (completed.stderr or "")


def main() -> int:
    current = _run([*_python(), "-m", "alembic", "current"])
    heads = _run([*_python(), "-m", "alembic", "heads"])
    print("current:\n", current)
    print("heads:\n", heads)
    _run([*_python(), "-m", "alembic", "upgrade", "head"])
    after = _run([*_python(), "-m", "alembic", "current"])
    print("after upgrade:\n", after)
    head_ids = {line.split()[0] for line in heads.splitlines() if line.strip()}
    if not any(item in after for item in head_ids):
        print("FAIL current revision is not Alembic head")
        return 1
    print("migration verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
