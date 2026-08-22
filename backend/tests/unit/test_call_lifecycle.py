"""Internal call lifecycle API tests."""

from __future__ import annotations

import uuid

import pytest
from starlette.testclient import TestClient

from app.main import app
from app.modules.telephony.factory import reset_telephony_provider, set_telephony_provider
from app.modules.telephony.twilio.provider import TwilioTelephonyProvider
from tests.unit.test_telephony import MockTwilioProvider

API = "/api/v1"
INTERNAL_HEADERS = {"X-Internal-Token": "test-internal-key"}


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
        email = f"p9-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            f"{API}/auth/register",
            json={
                "email": email,
                "password": "securepass123",
                "full_name": "P9 User",
                "organization_name": "P9 Org",
            },
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        me = client.get(f"{API}/users/me", headers=headers).json()
        tenant_id = me["tenant_id"]
        agent = client.post(
            f"{API}/agents/",
            headers=headers,
            json={"name": "P9 Agent", "system_prompt": "Hello"},
        ).json()
        phone = f"+1555{uuid.uuid4().int % 10000000:07d}"
        client.post(
            f"{API}/agents/{agent['id']}/deploy",
            headers=headers,
            json={"phone_number": phone},
        )
        yield client, headers, agent, tenant_id


def test_internal_transcript_append(authed_client):
    client, headers, agent, tenant_id = authed_client
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()

    resp = client.post(
        f"{API}/internal/calls/{call['id']}/transcript",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": tenant_id,
            "speaker": "caller",
            "role": "user",
            "text": "Hello there",
            "is_final": True,
        },
    )
    assert resp.status_code == 204

    transcript = client.get(f"{API}/calls/{call['id']}/transcript", headers=headers).json()
    assert "Hello there" in transcript["transcript"]
    assert transcript["segments"]
    assert transcript["segments"][0]["speaker"] == "caller"


def test_internal_transcript_wrong_tenant_rejected(authed_client):
    client, headers, agent, tenant_id = authed_client
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()

    resp = client.post(
        f"{API}/internal/calls/{call['id']}/transcript",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": str(uuid.uuid4()),
            "speaker": "caller",
            "role": "user",
            "text": "Nope",
            "is_final": True,
        },
    )
    assert resp.status_code == 404


def test_terminal_status_not_regressed_via_webhook(authed_client, mock_twilio):
    client, headers, agent, _ = authed_client
    create = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()

    sig = {"X-Twilio-Signature": "valid-signature"}
    client.post(
        f"{API}/telephony/twilio/status",
        data={
            "CallSid": create["provider_call_id"],
            "CallStatus": "completed",
            "CallDuration": "30",
            "SequenceNumber": "1",
        },
        headers=sig,
    )
    client.post(
        f"{API}/telephony/twilio/status",
        data={
            "CallSid": create["provider_call_id"],
            "CallStatus": "ringing",
            "SequenceNumber": "2",
        },
        headers=sig,
    )

    detail = client.get(f"{API}/calls/{create['id']}", headers=headers).json()
    assert detail["status"] == "completed"


def test_outbound_failure_persists_call(authed_client):
    client, headers, agent, _ = authed_client
    failing = MockTwilioProvider()

    async def fail_initiate(context):  # noqa: ARG001
        raise RuntimeError("Twilio API unavailable")

    failing.initiate_outbound_call = fail_initiate  # type: ignore[method-assign]
    reset_telephony_provider()
    set_telephony_provider(failing)

    resp = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "failed"
    assert body["failure_reason"]

    listed = client.get(f"{API}/calls/", headers=headers).json()
    assert any(c["id"] == body["id"] for c in listed["items"])
    reset_telephony_provider()
    set_telephony_provider(MockTwilioProvider())


def test_voice_session_upsert_is_tenant_scoped(authed_client):
    client, headers, agent, tenant_id = authed_client
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()

    ok = client.post(
        f"{API}/internal/calls/{call['id']}/voice-session",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": tenant_id,
            "conversation_state": "listening",
            "session_key": str(uuid.uuid4()),
        },
    )
    assert ok.status_code == 204

    denied = client.post(
        f"{API}/internal/calls/{call['id']}/voice-session",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": str(uuid.uuid4()),
            "conversation_state": "speaking",
        },
    )
    assert denied.status_code in {404, 403}


def test_voice_session_checkpoint_and_get_recovery(authed_client):
    client, headers, agent, tenant_id = authed_client
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    ok = client.post(
        f"{API}/internal/calls/{call['id']}/voice-session",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": tenant_id,
            "conversation_state": "thinking",
            "turn_index": 3,
            "facts": {"customer_name": "Ada"},
            "recovery_status": "checkpointed",
            "active_providers": {"llm": "openai"},
            "retry_state": {"count": 1},
        },
    )
    assert ok.status_code == 204
    recovered = client.get(
        f"{API}/internal/calls/{call['id']}/voice-session",
        headers=INTERNAL_HEADERS,
        params={"tenant_id": tenant_id},
    )
    assert recovered.status_code == 200
    body = recovered.json()
    assert body["found"] is True
    assert body["facts"]["customer_name"] == "Ada"
    assert body["turn_index"] == 3
    denied = client.get(
        f"{API}/internal/calls/{call['id']}/voice-session",
        headers=INTERNAL_HEADERS,
        params={"tenant_id": str(uuid.uuid4())},
    )
    assert denied.status_code in {404, 403}


def test_reliability_ingest_is_idempotent_and_tenant_scoped(authed_client):
    client, headers, agent, tenant_id = authed_client
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    payload = {
        "tenant_id": tenant_id,
        "call_id": call["id"],
        "event_type": "voice.provider.failed",
        "payload": {"category": "llm"},
        "dedup_key": f"llm-fail:{call['id']}",
        "provider": "openai",
        "category": "llm",
        "success": False,
        "error": "timeout",
        "dependency": "llm:openai",
    }
    first = client.post(f"{API}/internal/reliability/events", headers=INTERNAL_HEADERS, json=payload)
    second = client.post(f"{API}/internal/reliability/events", headers=INTERNAL_HEADERS, json=payload)
    assert first.status_code == 204
    assert second.status_code == 204
    events = client.get(f"{API}/reliability/events", headers=headers).json()
    matches = [item for item in events if item.get("event_type") == "voice.provider.failed"]
    assert len(matches) == 1
    overview = client.get(f"{API}/operations/overview", headers=headers)
    assert overview.status_code == 200
    body = overview.json()
    assert body["system"]
    assert all(item["status"] != "healthy" or item["name"] for item in body["system"])
    other = client.post(
        f"{API}/internal/reliability/events",
        headers=INTERNAL_HEADERS,
        json={**payload, "tenant_id": str(uuid.uuid4()), "dedup_key": f"other:{call['id']}"},
    )
    assert other.status_code in {404, 403}


def test_publish_creates_immutable_agent_version(authed_client):
    client, headers, agent, _tenant_id = authed_client
    published = client.post(f"{API}/agents/{agent['id']}/publish", headers=headers)
    assert published.status_code == 200
    assert published.json()["current_version"] >= 1
    versions = client.get(f"{API}/agents/{agent['id']}/versions", headers=headers)
    assert versions.status_code == 200
    rows = versions.json()
    assert len(rows) >= 1
    assert rows[0]["config_hash"]
    score = client.get(f"{API}/agents/{agent['id']}/score", headers=headers)
    assert score.status_code == 200
    assert score.json()["csat_claimed"] is False
