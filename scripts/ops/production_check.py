"""Production readiness check. Reports skip vs fail honestly."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _python() -> list[str]:
    if shutil.which("py"):
        return ["py", "-3"]
    return [sys.executable]


def _run(command: list[str], *, cwd: Path | None = None) -> int:
    print("+", " ".join(command), flush=True)
    completed = subprocess.run(command, cwd=str(cwd or ROOT))
    return completed.returncode


def main() -> int:
    failures = 0
    backend = ROOT / "backend"
    ai = ROOT / "ai-services"

    failures += _run([*_python(), "-m", "pytest", "tests/", "-q"], cwd=backend) != 0
    failures += _run([*_python(), "-m", "pytest", "tests/", "-q"], cwd=ai) != 0

    if (ROOT / "package.json").exists() and shutil.which("npm"):
        failures += _run(["npm", "test", "--workspace=apps/web", "--", "--watchAll=false"]) != 0
        failures += _run(["npm", "run", "build"]) != 0
    else:
        print("SKIP frontend test/build: npm not available")

    alembic_current = _run([*_python(), "-m", "alembic", "current"], cwd=backend)
    alembic_heads = _run([*_python(), "-m", "alembic", "heads"], cwd=backend)
    if alembic_current != 0 or alembic_heads != 0:
        print("FAIL alembic current/heads")
        failures += 1

    if shutil.which("docker"):
        compose = subprocess.run(["docker", "compose", "ps"], cwd=ROOT, capture_output=True, text=True)
        print(compose.stdout or compose.stderr)
    else:
        print("SKIP docker compose ps: docker not available")

    smoke = ROOT / "scripts" / "ops" / "smoke_test.py"
    if smoke.exists():
        code = _run([*_python(), str(smoke)])
        if code == 2:
            print("SKIP smoke: live stack is not reachable")
        elif code != 0:
            print("FAIL smoke: stack is reachable but a check failed")
            failures += 1
    print("production_check complete")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
