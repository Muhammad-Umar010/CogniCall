"""Call intelligence tests — mocked LLM at ai-services boundary."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from starlette.testclient import TestClient

from app.main import app
from app.modules.telephony.factory import reset_telephony_provider, set_telephony_provider
from tests.unit.test_telephony import MockTwilioProvider

API = "/api/v1"
INTERNAL_HEADERS = {"X-Internal-Token": "test-internal-key"}

MOCK_INTEL_RESULT = {
    "status": "completed",
    "model_provider": "openai",
    "model_name": "gpt-4o",
    "prompt_version": "1.0.0",
    "processing_version": "1.0.0",
    "result": {
        "summary": "Customer called about billing and the agent resolved the issue.",
        "short_summary": "Billing issue resolved.",
        "outcome": "resolved",
        "outcome_confidence": 0.9,
        "outcome_reason": "Issue addressed in call",
        "primary_intent": "billing_question",
        "intent_confidence": 0.85,
        "secondary_intents": [],
        "overall_sentiment": "neutral",
        "sentiment_score": 0.1,
        "sentiment_confidence": 0.8,
        "sentiment_reason": "Polite exchange",
        "topics": [{"name": "billing", "confidence": 0.9, "reference_text": "invoice question"}],
        "action_items": [{"description": "Send receipt", "priority": "low", "responsible_party": "agent"}],
        "agent_performance_eval": {"resolution_achieved": True, "helpfulness": "good"},
        "quality_score": 82.0,
        "quality_dimensions": [{"name": "resolution", "score": 85, "notes": "Resolved"}],
        "handoff_inference": {"requested_human": False, "escalation_indicators": []},
    },
}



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
        email = f"intel-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            f"{API}/auth/register",
            json={
                "email": email,
                "password": "securepass123",
                "full_name": "Intel User",
                "organization_name": "Intel Org",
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
            json={"name": "Intel Agent", "system_prompt": "Be helpful"},
        ).json()
        phone = f"+1555{uuid.uuid4().int % 10000000:07d}"
        client.post(
            f"{API}/agents/{agent['id']}/deploy",
            headers=headers,
            json={"phone_number": phone},
        )
        yield client, headers, agent, tenant_id


def _create_call_with_transcript(client, headers, agent, tenant_id) -> str:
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
            "text": "I need help with my billing invoice",
            "is_final": True,
        },
    )
    client.post(
        f"{API}/internal/calls/{call_id}/transcript",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": tenant_id,
            "speaker": "assistant",
            "role": "assistant",
            "text": "I can help you with that billing question.",
            "is_final": True,
        },
    )
    client.post(
        f"{API}/internal/calls/{call_id}/finalize",
        headers=INTERNAL_HEADERS,
        json={"tenant_id": tenant_id, "status": "completed", "duration_seconds": 120},
    )
    return call_id


def test_get_intelligence_unauthorized():
    with TestClient(app) as client:
        resp = client.get(f"{API}/calls/{uuid.uuid4()}/intelligence")
        assert resp.status_code == 401


def test_get_intelligence_pending(authed_client):
    client, headers, agent, _ = authed_client
    call = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559876543"},
    ).json()
    resp = client.get(f"{API}/calls/{call['id']}/intelligence", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["processing_status"] == "pending"


def test_processor_persists_intelligence(authed_client):
    client, headers, agent, tenant_id = authed_client
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ):
        call_id = _create_call_with_transcript(client, headers, agent, tenant_id)

    resp = client.get(f"{API}/calls/{call_id}/intelligence", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["processing_status"] == "completed"
    assert body["summary"] == MOCK_INTEL_RESULT["result"]["summary"]
    assert body["outcome"] == "resolved"
    assert len(body["topics"]) == 1
    assert len(body["action_items"]) == 1
    assert body["quality"] is not None


def test_processor_idempotent_skips_completed(authed_client):
    client, headers, agent, tenant_id = authed_client
    mock_analyze = AsyncMock(return_value=MOCK_INTEL_RESULT)
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=mock_analyze,
    ):
        call_id = _create_call_with_transcript(client, headers, agent, tenant_id)
        assert mock_analyze.call_count == 1

        finalize = client.post(
            f"{API}/internal/calls/{call_id}/finalize",
            headers=INTERNAL_HEADERS,
            json={"tenant_id": tenant_id, "status": "completed"},
        )
        assert finalize.status_code == 204

    assert mock_analyze.call_count == 1


def test_processor_skips_empty_transcript(authed_client):
    client, headers, agent, tenant_id = authed_client
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence"
    ) as mock_analyze:
        call = client.post(
            f"{API}/calls/outbound",
            headers=headers,
            json={"agent_id": agent["id"], "phone_number": "+15559876543"},
        ).json()
        call_id = call["id"]
        client.post(
            f"{API}/internal/calls/{call_id}/finalize",
            headers=INTERNAL_HEADERS,
            json={"tenant_id": tenant_id, "status": "completed"},
        )
        mock_analyze.assert_not_called()

    resp = client.get(f"{API}/calls/{call_id}/intelligence", headers=headers)
    assert resp.json()["processing_status"] == "skipped"


def test_intelligence_tenant_isolation(authed_client):
    client_a, headers_a, agent_a, tenant_a = authed_client
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ):
        call_id = _create_call_with_transcript(client_a, headers_a, agent_a, tenant_a)

    email = f"intel-b-{uuid.uuid4().hex[:8]}@example.com"
    reg = client_a.post(
        f"{API}/auth/register",
        json={
            "email": email,
            "password": "securepass123",
            "full_name": "Tenant B",
            "organization_name": "Org B",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    resp = client_a.get(f"{API}/calls/{call_id}/intelligence", headers=headers_b)
    assert resp.status_code == 404


def test_reprocess_schedules(authed_client):
    client, headers, agent, tenant_id = authed_client
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ):
        call_id = _create_call_with_transcript(client, headers, agent, tenant_id)

    with patch(
        "app.modules.intelligence.processor._process_call_intelligence",
        new=AsyncMock(),
    ) as mock_process:
        resp = client.post(f"{API}/calls/{call_id}/intelligence/reprocess", headers=headers)
        assert resp.status_code == 202
        mock_process.assert_called_once()


def test_summary_topics_action_items_quality_endpoints(authed_client):
    client, headers, agent, tenant_id = authed_client
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ):
        call_id = _create_call_with_transcript(client, headers, agent, tenant_id)

    summary = client.get(f"{API}/calls/{call_id}/summary", headers=headers).json()
    assert summary["summary"] == MOCK_INTEL_RESULT["result"]["summary"]

    topics = client.get(f"{API}/calls/{call_id}/topics", headers=headers).json()
    assert len(topics) == 1
    assert topics[0]["name"] == "billing"

    items = client.get(f"{API}/calls/{call_id}/action-items", headers=headers).json()
    assert len(items) == 1

    quality = client.get(f"{API}/calls/{call_id}/quality", headers=headers).json()
    assert quality["quality_score"] == 82.0


def test_analytics_intelligence_endpoint(authed_client):
    client, headers, agent, tenant_id = authed_client
    with patch(
        "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
        new=AsyncMock(return_value=MOCK_INTEL_RESULT),
    ):
        _create_call_with_transcript(client, headers, agent, tenant_id)

    overview = client.get(f"{API}/analytics/overview", headers=headers).json()
    assert overview["intelligence_processed_count"] >= 1
    assert overview["resolution_rate"] is not None

    intel = client.get(f"{API}/analytics/intelligence?period=30d", headers=headers).json()
    assert intel["completed_intelligence_count"] >= 1
    assert "sentiment_distribution" in intel
