"""Phase 21 production security regression tests."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException

from app.core.config.settings import get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security.cookies import ACCESS_COOKIE, SESSION_COOKIE
from app.core.security.jwt import create_access_token, decode_token
from app.core.security.secrets import jwt_secret_is_insecure, validate_runtime_secrets
from app.core.security.ssrf import UnsafeUrlError, configured_webhook_url, validate_external_url
from app.modules.customers.planner import compact_customer_context
from tests.conftest import API, INTERNAL_HEADERS, register_test_user


def test_unauthenticated_protected_routes_return_401(client):
    assert client.get(f"{API}/users/me").status_code == 401
    assert client.get(f"{API}/agents/").status_code == 401
    assert client.get(f"{API}/campaigns/").status_code == 401
    assert client.get(f"{API}/customers/").status_code == 401
    assert client.get(f"{API}/operations/workflows").status_code == 401


def test_invalid_and_expired_jwt_rejected(client):
    assert client.get(
        f"{API}/users/me",
        headers={"Authorization": "Bearer not-a-token"},
    ).status_code == 401
    expired = create_access_token({"sub": "user-1", "tenant_id": "tenant-1"}, expires_delta=timedelta(seconds=-5))
    assert decode_token(expired) is None
    assert client.get(
        f"{API}/users/me",
        headers={"Authorization": f"Bearer {expired}"},
    ).status_code == 401


def test_login_sets_httponly_cookies(client):
    headers, email = register_test_user(client)
    login = client.post(f"{API}/auth/login", json={"email": email, "password": "securepass123"})
    assert login.status_code == 200
    assert ACCESS_COOKIE in login.cookies
    assert SESSION_COOKIE in login.cookies
    set_cookie = login.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    profile = client.get(f"{API}/users/me")
    assert profile.status_code == 200
    assert headers["Authorization"].startswith("Bearer ")


def test_jwt_expiration_matches_cookie_settings():
    settings = get_settings()
    assert settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES == 30
    assert settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS == 7


def test_insecure_jwt_and_missing_internal_key_fail_closed_in_production():
    assert jwt_secret_is_insecure("change-me") is True
    assert jwt_secret_is_insecure("secret") is True
    assert jwt_secret_is_insecure("change-me-to-a-secure-random-string") is True
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        validate_runtime_secrets(
            app_env="production",
            jwt_secret="change-me",
            internal_api_key="long-enough-internal-key",
        )
    with pytest.raises(RuntimeError, match="INTERNAL_API_KEY"):
        validate_runtime_secrets(
            app_env="production",
            jwt_secret="a" * 32,
            internal_api_key="",
        )
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        validate_runtime_secrets(
            app_env="production",
            jwt_secret="a" * 32,
            internal_api_key="long-enough-internal-key",
            cors_origins=["*"],
        )
    validate_runtime_secrets(
        app_env="development",
        jwt_secret="change-me",
        internal_api_key="",
        cors_origins=["*"],
    )
    validate_runtime_secrets(
        app_env="production",
        jwt_secret="a" * 32,
        internal_api_key="long-enough-internal-key",
        cors_origins=["https://app.cognicall.example"],
    )


def test_internal_api_missing_and_wrong_key_rejected(client):
    missing = client.post(f"{API}/internal/tools/execute", json={"tenant_id": "00000000-0000-0000-0000-000000000001", "tool_id": "check_operating_hours", "arguments": {}})
    assert missing.status_code == 401
    wrong = client.post(
        f"{API}/internal/tools/execute",
        headers={"X-Internal-Token": "wrong-key"},
        json={"tenant_id": "00000000-0000-0000-0000-000000000001", "tool_id": "check_operating_hours", "arguments": {}},
    )
    assert wrong.status_code == 401


def test_internal_api_valid_key_accepted(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Hours Agent"}).json()
    profile = client.get(f"{API}/users/me", headers=headers).json()
    result = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile["tenant_id"],
            "agent_id": agent["id"],
            "tool_id": "check_operating_hours",
            "arguments": {},
        },
    )
    assert result.status_code == 200
    assert result.json()["success"] is True


def test_cross_tenant_api_access_denied(client):
    headers_a, _ = register_test_user(client)
    headers_b, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers_a, json={"name": "Tenant A Agent"}).json()
    campaign = client.post(f"{API}/campaigns/", headers=headers_a, json={"name": "Tenant A Campaign"}).json()
    customer = client.post(
        f"{API}/customers",
        headers=headers_a,
        json={"phone_number": "+15555550199", "display_name": "Ada"},
    ).json()
    assert client.get(f"{API}/agents/{agent['id']}", headers=headers_b).status_code == 404
    assert client.get(f"{API}/campaigns/{campaign['id']}", headers=headers_b).status_code == 404
    assert client.get(f"{API}/customers/{customer['id']}", headers=headers_b).status_code == 404


def test_cross_tenant_internal_tool_cannot_use_foreign_agent(client):
    headers_a, _ = register_test_user(client)
    headers_b, _ = register_test_user(client)
    agent_a = client.post(f"{API}/agents/", headers=headers_a, json={"name": "A Agent"}).json()
    profile_b = client.get(f"{API}/users/me", headers=headers_b).json()
    result = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile_b["tenant_id"],
            "agent_id": agent_a["id"],
            "tool_id": "check_operating_hours",
            "arguments": {},
        },
    )
    assert result.status_code in {200, 404}
    if result.status_code == 200:
        assert result.json()["success"] is False


def test_empty_tool_allowlist_and_missing_agent_are_denied(client):
    headers, _ = register_test_user(client)
    profile = client.get(f"{API}/users/me", headers=headers).json()
    missing_agent = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile["tenant_id"],
            "tool_id": "check_operating_hours",
            "arguments": {},
        },
    )
    assert missing_agent.status_code == 200
    assert missing_agent.json()["success"] is False
    assert missing_agent.json()["status"] == "unauthorized"

    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Restricted"}).json()
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Empty Allowlist", "allowed_tools": []},
    ).json()
    denied = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile["tenant_id"],
            "agent_id": agent["id"],
            "campaign_id": campaign["id"],
            "tool_id": "check_operating_hours",
            "arguments": {},
        },
    )
    assert denied.status_code == 200
    assert denied.json()["success"] is False
    assert denied.json()["status"] == "unauthorized"


def test_model_supplied_webhook_is_ignored_and_ssrf_targets_blocked():
    ignored = configured_webhook_url({}, {"webhook_url": "https://attacker.example/hook"}, "appointment_book")
    assert ignored is None
    trusted = configured_webhook_url(
        {"webhook_url": "https://example.com/hooks/book"},
        {"webhook_url": "https://attacker.example/hook"},
        "appointment_book",
    )
    assert trusted == "https://example.com/hooks/book"
    for url in (
        "http://example.com/hook",
        "https://localhost/admin",
        "https://127.0.0.1/admin",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.8/internal",
        "file:///etc/passwd",
    ):
        with pytest.raises(UnsafeUrlError):
            validate_external_url(url)


def test_security_headers_present(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "strict-origin" in response.headers["Referrer-Policy"]


def test_websocket_rejects_cross_tenant_and_missing_token(client):
    headers, _ = register_test_user(client)
    profile = client.get(f"{API}/users/me", headers=headers).json()
    token = headers["Authorization"].split(" ", 1)[1]
    other = register_test_user(client)[0]
    other_profile = client.get(f"{API}/users/me", headers=other).json()
    client.cookies.clear()
    with pytest.raises(Exception):
        with client.websocket_connect(f"{API}/ws/calls/{profile['tenant_id']}"):
            pass
    with pytest.raises(Exception):
        with client.websocket_connect(
            f"{API}/ws/calls/{other_profile['tenant_id']}?token={token}"
        ):
            pass
    with client.websocket_connect(
        f"{API}/ws/calls/{profile['tenant_id']}?token={token}"
    ) as ws:
        message = ws.receive_json()
        assert message["type"] == "connection.established"
        assert message["tenant_id"] == profile["tenant_id"]


def test_memory_trust_metadata_is_exposed_to_llm():
    prompt = compact_customer_context(
        {
            "customer": {"display_name": "Ada", "phone_number": "+15555550100"},
            "lifecycle": {"state": "interested", "source": "human"},
            "memories": [
                {"key": "preferred_time", "value": "Wednesday", "source_kind": "verified_fact", "is_verified": True},
                {"key": "mood", "value": "happy", "source_kind": "ai_inference", "is_verified": False},
            ],
        }
    )
    assert "ai_inference" in prompt
    assert "verified_fact" in prompt
    assert "untrusted" in prompt
    assert "trusted" in prompt
    assert "Never promote ai_inference" in prompt


@pytest.mark.asyncio
async def test_rate_limit_allows_then_blocks(monkeypatch):
    monkeypatch.delenv("AUTH_RATE_LIMIT_DISABLED", raising=False)
    redis = AsyncMock()
    redis.incr = AsyncMock(side_effect=[1, 2, 3])
    redis.expire = AsyncMock()
    redis.ttl = AsyncMock(return_value=12)

    async def fake_get_redis():
        return redis

    with patch("app.core.rate_limit.get_redis", fake_get_redis):
        await enforce_rate_limit("auth:login:test", limit=2, window_seconds=60)
        await enforce_rate_limit("auth:login:test", limit=2, window_seconds=60)
        with pytest.raises(HTTPException) as exc:
            await enforce_rate_limit("auth:login:test", limit=2, window_seconds=60)
        assert exc.value.status_code == 429


def test_refresh_accepts_httponly_cookie_without_body(client):
    register_test_user(client)
    refresh = client.post(f"{API}/auth/refresh", json={})
    assert refresh.status_code == 200
    assert ACCESS_COOKIE in refresh.cookies
    profile = client.get(f"{API}/users/me")
    assert profile.status_code == 200


def test_refresh_without_token_or_cookie_returns_401(client):
    assert client.post(f"{API}/auth/refresh", json={}).status_code == 401
    assert client.post(f"{API}/auth/refresh").status_code == 401
