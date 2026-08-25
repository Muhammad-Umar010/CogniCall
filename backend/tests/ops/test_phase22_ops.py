"""Phase 22 production operations tests."""

from __future__ import annotations

import pytest

from app.core.observability.metrics import increment, snapshot
from app.core.observability.redaction import redact_text
from app.core.security.secrets import jwt_secret_is_insecure, validate_runtime_secrets
from tests.conftest import API


def test_ready_endpoint_shape_and_no_secrets(client):
    response = client.get("/ready")
    assert response.status_code in {200, 503}
    body = response.json()
    assert body["service"] == "cognicall-api"
    assert body["status"] in {"ready", "not_ready"}
    assert "postgres" in body["dependencies"]
    assert "redis" in body["dependencies"]
    assert "cognicall_dev" not in response.text
    assert "password" not in response.text.lower() or "cognicall_dev" not in response.text


def test_metrics_endpoint_has_no_customer_content(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "cognicall_" in response.text
    assert "Authorization" not in response.text
    assert "Bearer " not in response.text


def test_request_id_is_echoed(client):
    response = client.get("/health", headers={"X-Request-ID": "phase22-trace"})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == "phase22-trace"


def test_protected_routes_remain_unauthenticated_401(client):
    assert client.get(f"{API}/users/me").status_code == 401
    assert client.get(f"{API}/operations/overview").status_code == 401


def test_log_redaction_strips_secrets():
    text = redact_text("Authorization: Bearer abc.def.ghi postgres://user:supersecret@db/app")
    assert "supersecret" not in text
    assert "abc.def.ghi" not in text
    assert "[REDACTED]" in text


def test_production_rejects_development_database_password():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        validate_runtime_secrets(
            app_env="production",
            jwt_secret="a" * 32,
            internal_api_key="long-enough-internal-key",
            cors_origins=["https://app.example"],
            database_url="postgresql+asyncpg://cognicall:cognicall_dev@postgres:5432/cognicall",
        )


def test_optional_providers_are_not_required_in_production():
    validate_runtime_secrets(
        app_env="production",
        jwt_secret="a" * 32,
        internal_api_key="long-enough-internal-key",
        cors_origins=["https://app.example"],
        database_url="postgresql+asyncpg://cognicall:prod-password@postgres:5432/cognicall",
        redis_url="redis://redis:6379/0",
    )
    assert jwt_secret_is_insecure("change-me") is True


@pytest.mark.asyncio
async def test_metrics_increment_is_numeric_only():
    await increment("calls_started", 1)
    values = await snapshot()
    assert isinstance(values["calls_started"], int)
    assert values["calls_started"] >= 1
    assert "phone" not in str(values)
