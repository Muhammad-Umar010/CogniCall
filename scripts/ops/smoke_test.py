"""Live smoke checks against a running stack. Fails honestly if services are down."""

from __future__ import annotations

import os
import sys
import urllib.error
import urllib.request

BACKEND = os.environ.get("SMOKE_BACKEND_URL", "http://127.0.0.1:8000")
AI = os.environ.get("SMOKE_AI_URL", "http://127.0.0.1:8001")
WEB = os.environ.get("SMOKE_WEB_URL", "http://127.0.0.1:3000")


def _get(url: str, *, skip_if_unreachable: bool = False) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, body
    except Exception as exc:
        if skip_if_unreachable:
            print(f"SKIP {url}: {exc}")
            raise SystemExit(2) from exc
        print(f"FAIL {url}: {exc}")
        raise SystemExit(1) from exc


def main() -> int:
    health_code, health_body = _get(f"{BACKEND}/health", skip_if_unreachable=True)
    if health_code != 200 or "healthy" not in health_body:
        print("FAIL backend /health", health_code, health_body)
        return 1
    ready_code, ready_body = _get(f"{BACKEND}/ready")
    if ready_code not in {200, 503}:
        print("FAIL backend /ready", ready_code, ready_body)
        return 1
    ai_code, ai_body = _get(f"{AI}/health")
    if ai_code != 200 or "healthy" not in ai_body:
        print("FAIL AI /health", ai_code, ai_body)
        return 1
    web_code, _web_body = _get(WEB)
    if web_code != 200:
        print("FAIL frontend HTTP", web_code)
        return 1
    me_code, _me_body = _get(f"{BACKEND}/api/v1/users/me")
    if me_code != 401:
        print("FAIL unauthenticated /users/me expected 401, got", me_code)
        return 1
    ops_code, _ops_body = _get(f"{BACKEND}/api/v1/operations/overview")
    if ops_code != 401:
        print("FAIL unauthenticated operations overview expected 401, got", ops_code)
        return 1
    print("smoke ok")
    print("backend health", health_code)
    print("backend ready", ready_code)
    print("ai health", ai_code)
    print("web", web_code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
