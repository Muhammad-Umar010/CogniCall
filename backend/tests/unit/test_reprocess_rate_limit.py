"""Intelligence reprocess rate limiting tests."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from starlette.testclient import TestClient

from app.core.rate_limit import REPROCESS_MAX_REQUESTS, REPROCESS_WINDOW_SECONDS
from app.main import app
from app.modules.telephony.factory import reset_telephony_provider, set_telephony_provider
from tests.unit.test_intelligence import INTERNAL_HEADERS, MOCK_INTEL_RESULT
from tests.unit.test_telephony import MockTwilioProvider

API = "/api/v1"


@pytest.fixture(autouse=True)
def internal_api_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "test-internal-key")
    from app.core.config.settings import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def mock_twilio():
    provider = MockTwilioProvider()
    reset_telephony_provider()
    set_telephony_provider(provider)
    yield provider
    reset_telephony_provider()


@pytest.fixture
def authed_client(mock_twilio):
    with TestClient(app) as client:
        email = f"ratelimit-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            f"{API}/auth/register",
            json={
                "email": email,
                "password": "securepass123",
                "full_name": "Rate User",
                "organization_name": "Rate Org",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        me = client.get(f"{API}/users/me", headers=headers).json()
        tenant_id = me["tenant_id"]
        agent = client.post(
            f"{API}/agents/",
            headers=headers,
            json={"name": "Rate Agent", "system_prompt": "Be helpful"},
        ).json()
        phone = f"+1555{uuid.uuid4().int % 10000000:07d}"
        client.post(
            f"{API}/agents/{agent['id']}/deploy",
            headers=headers,
            json={"phone_number": phone},
        )
        yield client, headers, agent, tenant_id


def _create_completed_call(client, headers, agent, tenant_id) -> str:
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    call_id = call["id"]
    client.post(
        f"{API}/internal/calls/{call_id}/transcript",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": tenant_id,
            "speaker": "caller",
            "role": "user",
            "text": "Hello",
            "is_final": True,
        },
    )
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ):
        client.post(
            f"{API}/internal/calls/{call_id}/finalize",
            headers=INTERNAL_HEADERS,
            json={"tenant_id": tenant_id, "status": "completed"},
        )
    return call_id


@pytest.mark.asyncio
async def test_rate_limit_allows_initial_requests():
    from app.core.rate_limit import check_intelligence_reprocess_limit
    from app.core.redis.client import close_redis, get_redis

    tenant_id = uuid.uuid4()
    call_id = uuid.uuid4()
    user_id = uuid.uuid4()
    redis = await get_redis()
    await redis.delete(f"intel:reprocess:{tenant_id}:{call_id}:{user_id}")

    for _ in range(REPROCESS_MAX_REQUESTS):
        allowed, retry_after = await check_intelligence_reprocess_limit(
            tenant_id=tenant_id, call_id=call_id, user_id=user_id
        )
        assert allowed is True
        assert retry_after is None

    allowed, retry_after = await check_intelligence_reprocess_limit(
        tenant_id=tenant_id, call_id=call_id, user_id=user_id
    )
    assert allowed is False
    assert retry_after is not None
    assert 0 < retry_after <= REPROCESS_WINDOW_SECONDS

    await redis.delete(f"intel:reprocess:{tenant_id}:{call_id}:{user_id}")
    await close_redis()


@pytest.mark.asyncio
async def test_rate_limit_tenant_isolation():
    from app.core.rate_limit import check_intelligence_reprocess_limit
    from app.core.redis.client import close_redis, get_redis

    call_id = uuid.uuid4()
    user_id = uuid.uuid4()
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    redis = await get_redis()
    await redis.delete(f"intel:reprocess:{tenant_a}:{call_id}:{user_id}")
    await redis.delete(f"intel:reprocess:{tenant_b}:{call_id}:{user_id}")

    for _ in range(REPROCESS_MAX_REQUESTS + 1):
        await check_intelligence_reprocess_limit(
            tenant_id=tenant_a, call_id=call_id, user_id=user_id
        )

    allowed_a, _ = await check_intelligence_reprocess_limit(
        tenant_id=tenant_a, call_id=call_id, user_id=user_id
    )
    allowed_b, _ = await check_intelligence_reprocess_limit(
        tenant_id=tenant_b, call_id=call_id, user_id=user_id
    )
    assert allowed_a is False
    assert allowed_b is True

    await redis.delete(f"intel:reprocess:{tenant_a}:{call_id}:{user_id}")
    await redis.delete(f"intel:reprocess:{tenant_b}:{call_id}:{user_id}")
    await close_redis()


def test_reprocess_endpoint_rate_limited(authed_client):
    client, headers, agent, tenant_id = authed_client
    call_id = _create_completed_call(client, headers, agent, tenant_id)

    with patch(
        "app.modules.intelligence.processor._process_call_intelligence",
        new=AsyncMock(),
    ):
        for _ in range(REPROCESS_MAX_REQUESTS):
            resp = client.post(f"{API}/calls/{call_id}/intelligence/reprocess", headers=headers)
            assert resp.status_code == 202

        resp = client.post(f"{API}/calls/{call_id}/intelligence/reprocess", headers=headers)
        assert resp.status_code == 429
        body = resp.json()["detail"]
        assert body["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in resp.headers
