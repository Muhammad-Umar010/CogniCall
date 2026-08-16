"""Telephony integration tests — mocked Twilio provider boundary."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from starlette.testclient import TestClient

from app.main import app
from app.modules.telephony.factory import reset_telephony_provider, set_telephony_provider
from app.modules.telephony.protocol import CallStatusEvent, ProviderCallResult, RecordingEvent
from app.modules.telephony.twilio.provider import TwilioTelephonyProvider

API = "/api/v1"


class MockTwilioProvider(TwilioTelephonyProvider):
    def __init__(self) -> None:
        super().__init__(
            account_sid="ACtest",
            auth_token="test-token",
            from_number="+15550001111",
        )
        self.initiated: list[dict] = []

    def is_configured(self) -> bool:
        return True

    def verify_webhook_signature(self, url: str, params: dict[str, str], signature: str | None) -> bool:
        return signature == "valid-signature"

    async def initiate_outbound_call(self, context):
        sid = f"CA{uuid.uuid4().hex[:10]}"
        self.initiated.append(
            {
                "to": context.to_number,
                "from": context.from_number,
                "call_id": str(context.call_id),
                "sid": sid,
            }
        )
        return ProviderCallResult(provider_call_id=sid, status="initiating")

    def parse_status_event(self, params: dict[str, str]) -> CallStatusEvent:
        status_map = {
            "completed": "completed",
            "ringing": "ringing",
            "in-progress": "in_progress",
            "failed": "failed",
        }
        raw = params.get("CallStatus", "completed")
        return CallStatusEvent(
            provider_call_id=params.get("CallSid", ""),
            status=status_map.get(raw, "completed"),
            duration_seconds=int(params["CallDuration"]) if params.get("CallDuration") else None,
        )

    def parse_recording_event(self, params: dict[str, str]) -> RecordingEvent | None:
        if not params.get("RecordingSid"):
            return None
        return RecordingEvent(
            provider_call_id=params.get("CallSid", ""),
            recording_sid=params["RecordingSid"],
            recording_url=params.get("RecordingUrl"),
        )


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
        email = f"tel-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            f"{API}/auth/register",
            json={
                "email": email,
                "password": "securepass123",
                "full_name": "Tel User",
                "organization_name": "Tel Org",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        agent = client.post(
            f"{API}/agents/",
            headers=headers,
            json={"name": "Phone Agent", "system_prompt": "Hello"},
        ).json()
        phone = f"+1555{uuid.uuid4().int % 10000000:07d}"
        client.post(
            f"{API}/agents/{agent['id']}/deploy",
            headers=headers,
            json={"phone_number": phone},
        )
        yield client, headers, agent, phone


def test_telephony_status_requires_auth():
    with TestClient(app) as client:
        assert client.get(f"{API}/telephony/status").status_code == 401


def test_telephony_status_configured(authed_client, mock_twilio):
    client, headers, _, _phone = authed_client
    resp = client.get(f"{API}/telephony/status", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "twilio"
    assert body["configured"] is True


def test_outbound_call_creates_provider_call(authed_client, mock_twilio):
    client, headers, agent, _phone = authed_client
    resp = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] in ("initiating", "queued", "ringing")
    assert body["provider"] == "twilio"
    assert body["provider_call_id"].startswith("CA")
    assert len(mock_twilio.initiated) == 1


def test_webhook_signature_rejected(authed_client):
    client, _, _, _phone = authed_client
    resp = client.post(
        f"{API}/telephony/twilio/status",
        data={"CallSid": "CA123", "CallStatus": "completed"},
        headers={"X-Twilio-Signature": "invalid"},
    )
    assert resp.status_code == 403


def test_status_webhook_updates_call(authed_client, mock_twilio):
    client, headers, agent, _phone = authed_client
    create = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()

    resp = client.post(
        f"{API}/telephony/twilio/status",
        data={
            "CallSid": create["provider_call_id"],
            "CallStatus": "completed",
            "CallDuration": "42",
            "SequenceNumber": "1",
        },
        headers={"X-Twilio-Signature": "valid-signature"},
    )
    assert resp.status_code == 204

    detail = client.get(f"{API}/calls/{create['id']}", headers=headers).json()
    assert detail["status"] == "completed"
    assert detail["duration_seconds"] == 42


def test_inbound_routing_unknown_number(mock_twilio):
    with TestClient(app) as client:
        resp = client.post(
            f"{API}/telephony/twilio/voice",
            data={
                "CallSid": f"CAUNK{uuid.uuid4().hex[:12]}",
                "From": "+15551112222",
                "To": "+19998887777",
                "Direction": "inbound",
            },
            headers={"X-Twilio-Signature": "valid-signature"},
        )
        assert resp.status_code == 200
        assert "not configured" in resp.text.lower()


def test_inbound_routing_creates_call(authed_client, mock_twilio):
    client, headers, agent, phone = authed_client
    call_sid = f"CAIN{uuid.uuid4().hex[:10]}"
    resp = client.post(
        f"{API}/telephony/twilio/voice",
        data={
            "CallSid": call_sid,
            "From": "+15551112222",
            "To": phone,
            "Direction": "inbound",
        },
        headers={"X-Twilio-Signature": "valid-signature"},
    )
    assert resp.status_code == 200
    assert "<Stream" in resp.text

    calls = client.get(f"{API}/calls/?direction=inbound", headers=headers).json()
    assert calls["total"] >= 1
    assert any(c.get("provider_call_id") == call_sid for c in calls["items"])


def test_duplicate_status_webhook_idempotent(authed_client, mock_twilio):
    client, headers, agent, _phone = authed_client
    create = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    payload = {
        "CallSid": create["provider_call_id"],
        "CallStatus": "completed",
        "CallDuration": "10",
        "SequenceNumber": "9",
    }
    headers_sig = {"X-Twilio-Signature": "valid-signature"}
    assert client.post(f"{API}/telephony/twilio/status", data=payload, headers=headers_sig).status_code == 204
    assert client.post(f"{API}/telephony/twilio/status", data=payload, headers=headers_sig).status_code == 204


def test_recording_webhook_persists_metadata(authed_client, mock_twilio):
    client, headers, agent, _phone = authed_client
    create = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    recording_sid = f"RE{uuid.uuid4().hex[:10]}"
    resp = client.post(
        f"{API}/telephony/twilio/recording",
        data={
            "CallSid": create["provider_call_id"],
            "RecordingSid": recording_sid,
            "RecordingUrl": f"https://api.twilio.com/recording/{recording_sid}",
        },
        headers={"X-Twilio-Signature": "valid-signature"},
    )
    assert resp.status_code == 204
    detail = client.get(f"{API}/calls/{create['id']}", headers=headers).json()
    assert detail.get("recording_sid") == recording_sid


def test_twilio_not_configured_outbound_fails_honestly():
    reset_telephony_provider()
    unconfigured = TwilioTelephonyProvider(account_sid="", auth_token="", from_number="")
    set_telephony_provider(unconfigured)
    with TestClient(app) as client:
        email = f"nc-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            f"{API}/auth/register",
            json={
                "email": email,
                "password": "securepass123",
                "full_name": "NC User",
                "organization_name": "NC Org",
            },
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        agent = client.post(
            f"{API}/agents/",
            headers=headers,
            json={"name": "Agent", "system_prompt": "Hi"},
        ).json()
        client.post(f"{API}/agents/{agent['id']}/deploy", headers=headers, json={})
        resp = client.post(
            f"{API}/calls/outbound",
            headers=headers,
            json={"agent_id": agent["id"], "phone_number": "+15559876543"},
        )
        assert resp.status_code == 201
        assert resp.json()["status"] == "failed"
        assert resp.json()["failure_reason"]
    reset_telephony_provider()
