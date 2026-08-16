"""Transcript recovery from recordings — mocked provider boundaries."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from starlette.testclient import TestClient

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
        email = f"recovery-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            f"{API}/auth/register",
            json={
                "email": email,
                "password": "securepass123",
                "full_name": "Recovery User",
                "organization_name": "Recovery Org",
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
            json={"name": "Recovery Agent", "system_prompt": "Be helpful"},
        ).json()
        phone = f"+1555{uuid.uuid4().int % 10000000:07d}"
        client.post(
            f"{API}/agents/{agent['id']}/deploy",
            headers=headers,
            json={"phone_number": phone},
        )
        yield client, headers, agent, tenant_id


def _create_call_with_recording(client, headers, agent, tenant_id) -> tuple[str, str]:
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    call_id = call["id"]
    recording_sid = f"RE{uuid.uuid4().hex[:10]}"
    client.post(
        f"{API}/telephony/twilio/recording",
        data={
            "CallSid": call["provider_call_id"],
            "RecordingSid": recording_sid,
            "RecordingUrl": f"https://api.twilio.com/recording/{recording_sid}",
        },
        headers={"X-Twilio-Signature": "valid-signature"},
    )
    return call_id, tenant_id


def test_recovery_transcribes_recording_and_processes_intelligence(authed_client, monkeypatch):
    client, headers, agent, tenant_id = authed_client
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "test-token")
    from app.core.config.settings import get_settings

    get_settings.cache_clear()

    call_id, tenant_id = _create_call_with_recording(client, headers, agent, tenant_id)

    mock_transcribe = AsyncMock(return_value={"text": "Customer asked about billing", "confidence": 0.9})
    mock_analyze = AsyncMock(return_value=MOCK_INTEL_RESULT)

    with (
        patch(
            "app.modules.intelligence.transcript_recovery.TranscriptRecoveryService._download_recording",
            new=AsyncMock(return_value=(b"fake-audio", "audio/mpeg")),
        ),
        patch(
            "app.modules.intelligence.processor.AIServicesClient.transcribe_audio",
            new=mock_transcribe,
        ),
        patch(
            "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
            new=mock_analyze,
        ),
    ):
        client.post(
            f"{API}/internal/calls/{call_id}/finalize",
            headers=INTERNAL_HEADERS,
            json={"tenant_id": tenant_id, "status": "completed"},
        )

    intel = client.get(f"{API}/calls/{call_id}/intelligence", headers=headers).json()
    assert intel["processing_status"] == "completed"
    mock_transcribe.assert_called_once()
    mock_analyze.assert_called_once()

    transcript = client.get(f"{API}/calls/{call_id}/transcript", headers=headers).json()
    assert "billing" in (transcript.get("transcript") or "").lower()


def test_recovery_skips_when_twilio_not_configured(authed_client, monkeypatch):
    client, headers, agent, tenant_id = authed_client
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)
    monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)
    from app.core.config.settings import get_settings

    get_settings.cache_clear()

    call_id, tenant_id = _create_call_with_recording(client, headers, agent, tenant_id)

    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ) as mock_analyze:
        client.post(
            f"{API}/internal/calls/{call_id}/finalize",
            headers=INTERNAL_HEADERS,
            json={"tenant_id": tenant_id, "status": "completed"},
        )
        mock_analyze.assert_not_called()

    intel = client.get(f"{API}/calls/{call_id}/intelligence", headers=headers).json()
    assert intel["processing_status"] == "skipped"
    assert "Twilio" in (intel.get("processing_error") or "")


def test_recovery_fails_honestly_when_stt_not_configured(authed_client, monkeypatch):
    client, headers, agent, tenant_id = authed_client
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "test-token")
    from app.core.config.settings import get_settings

    get_settings.cache_clear()

    call_id, tenant_id = _create_call_with_recording(client, headers, agent, tenant_id)

    from app.clients.ai_services import AIServicesConfigurationError

    with (
        patch(
            "app.modules.intelligence.transcript_recovery.TranscriptRecoveryService._download_recording",
            new=AsyncMock(return_value=(b"fake-audio", "audio/mpeg")),
        ),
        patch(
            "app.modules.intelligence.processor.AIServicesClient.transcribe_audio",
            new=AsyncMock(side_effect=AIServicesConfigurationError("DEEPGRAM_API_KEY is not configured")),
        ),
        patch(
            "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
            new=AsyncMock(return_value=MOCK_INTEL_RESULT),
        ) as mock_analyze,
    ):
        client.post(
            f"{API}/internal/calls/{call_id}/finalize",
            headers=INTERNAL_HEADERS,
            json={"tenant_id": tenant_id, "status": "completed"},
        )
        mock_analyze.assert_not_called()

    intel = client.get(f"{API}/calls/{call_id}/intelligence", headers=headers).json()
    assert intel["processing_status"] == "failed"
    assert "DEEPGRAM" in (intel.get("processing_error") or "")
