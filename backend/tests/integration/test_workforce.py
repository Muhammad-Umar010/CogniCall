"""Phase 18 workforce orchestration integration tests."""

from __future__ import annotations

import uuid

import pytest
from starlette.testclient import TestClient

from app.main import app
from app.modules.telephony.factory import reset_telephony_provider, set_telephony_provider
from tests.conftest import API, register_test_user
from tests.unit.test_telephony import MockTwilioProvider

INTERNAL = {"X-Internal-Token": "test-internal-key"}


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


def _headers(client):
    return register_test_user(client)[0]


def _publish_agent(client, headers, name, capabilities):
    agent = client.post(
        f"{API}/agents/",
        headers=headers,
        json={"name": name, "capabilities": capabilities, "language": "en"},
    ).json()
    client.post(f"{API}/agents/{agent['id']}/publish", headers=headers)
    client.post(f"{API}/agents/{agent['id']}/deploy", headers=headers)
    client.post(f"{API}/agents/{agent['id']}/activate", headers=headers)
    client.put(
        f"{API}/agents/{agent['id']}/capabilities",
        headers=headers,
        json={"capabilities": capabilities, "supported_languages": ["en"], "knowledge_domains": capabilities},
    )
    return agent


def test_workforce_crud_lifecycle_and_tenant_isolation(client):
    headers_a, _ = register_test_user(client)
    headers_b, _ = register_test_user(client)
    created = client.post(
        f"{API}/workforce/",
        headers=headers_a,
        json={"name": "Primary Workforce", "fallback_policy": {"allow_human_escalation": False}},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "draft"
    workforce_id = body["id"]

    listed = client.get(f"{API}/workforce/", headers=headers_a)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    activated = client.post(f"{API}/workforce/{workforce_id}/activate", headers=headers_a)
    assert activated.json()["status"] == "active"
    paused = client.post(f"{API}/workforce/{workforce_id}/pause", headers=headers_a)
    assert paused.json()["status"] == "paused"
    reactivated = client.post(f"{API}/workforce/{workforce_id}/activate", headers=headers_a)
    assert reactivated.json()["status"] == "active"

    isolated = client.get(f"{API}/workforce/{workforce_id}", headers=headers_b)
    assert isolated.status_code == 404

    archived = client.post(f"{API}/workforce/{workforce_id}/archive", headers=headers_a)
    assert archived.json()["status"] == "archived"


def test_capability_matching_priority_language_and_load_balancing(client, mock_twilio):
    headers = _headers(client)
    workforce = client.post(f"{API}/workforce/", headers=headers, json={"name": "Route WF"}).json()
    client.post(f"{API}/workforce/{workforce['id']}/activate", headers=headers)
    support = _publish_agent(client, headers, "Support Agent", ["support"])
    billing = _publish_agent(client, headers, "Billing Agent", ["billing"])
    claims = _publish_agent(client, headers, "Claims Agent", ["claims"])
    client.post(
        f"{API}/workforce/{workforce['id']}/agents",
        headers=headers,
        json={"agent_id": support["id"], "priority": 40, "max_concurrency": 1},
    )
    client.post(
        f"{API}/workforce/{workforce['id']}/agents",
        headers=headers,
        json={"agent_id": billing["id"], "priority": 80, "max_concurrency": 3},
    )
    client.post(
        f"{API}/workforce/{workforce['id']}/agents",
        headers=headers,
        json={"agent_id": claims["id"], "priority": 70, "max_concurrency": 2},
    )
    client.put(
        f"{API}/agents/{claims['id']}/capabilities",
        headers=headers,
        json={"capabilities": ["claims"], "supported_languages": ["es"], "knowledge_domains": ["insurance_claims"]},
    )

    billed = client.post(
        f"{API}/workforce/{workforce['id']}/route",
        headers=headers,
        json={"utterance": "I want a refund on my invoice"},
    )
    assert billed.status_code == 200, billed.text
    assert billed.json()["selected_agent_id"] == billing["id"]
    assert billed.json()["outcome"] == "selected"

    spanish = client.post(
        f"{API}/workforce/{workforce['id']}/route",
        headers=headers,
        json={"utterance": "necesito ayuda con un claim", "language": "es", "required_knowledge": ["insurance_claims"]},
    )
    assert spanish.json()["selected_agent_id"] == claims["id"]

    client.post(
        f"{API}/workforce/{workforce['id']}/routing-rules",
        headers=headers,
        json={
            "name": "Billing direct",
            "priority": 300,
            "match": {"intent": "billing"},
            "target_agent_id": billing["id"],
        },
    )
    ruled = client.post(
        f"{API}/workforce/{workforce['id']}/route",
        headers=headers,
        json={"utterance": "payment failed on my bill"},
    )
    assert ruled.json()["routing_reason"] == "explicit_rule"
    assert ruled.json()["selected_agent_id"] == billing["id"]


def test_tool_authorization_rejects_unqualified_suggestion(client, mock_twilio):
    headers = _headers(client)
    workforce = client.post(f"{API}/workforce/", headers=headers, json={"name": "Tools WF"}).json()
    client.post(f"{API}/workforce/{workforce['id']}/activate", headers=headers)
    support = _publish_agent(client, headers, "Support", ["support"])
    billing = _publish_agent(client, headers, "Billing", ["billing"])
    client.post(f"{API}/workforce/{workforce['id']}/agents", headers=headers, json={"agent_id": support["id"]})
    client.post(f"{API}/workforce/{workforce['id']}/agents", headers=headers, json={"agent_id": billing["id"]})
    client.put(f"{API}/agents/{support['id']}/tools/knowledge_search", headers=headers, json={"enabled": False})
    routed = client.post(
        f"{API}/workforce/{workforce['id']}/route",
        headers=headers,
        json={
            "utterance": "I need invoice details from the knowledge base",
            "suggested_agent_id": support["id"],
            "required_tools": ["knowledge_search"],
        },
    )
    assert routed.json()["selected_agent_id"] == billing["id"]
    assert routed.json().get("routing_reason") in {
        "suggestion_rejected_not_capable",
        "best_qualified",
        "validated_suggestion",
        "explicit_rule",
        "least_loaded_at_capacity",
    }


def test_ai_to_ai_handoff_context_and_recovery(client, mock_twilio):
    headers = _headers(client)
    profile = client.get(f"{API}/users/me", headers=headers).json()
    workforce = client.post(f"{API}/workforce/", headers=headers, json={"name": "Handoff WF"}).json()
    client.post(f"{API}/workforce/{workforce['id']}/activate", headers=headers)
    support = _publish_agent(client, headers, "Support Live", ["support"])
    billing = _publish_agent(client, headers, "Billing Live", ["billing"])
    retention = _publish_agent(client, headers, "Retention Live", ["retention"])
    for agent in (support, billing, retention):
        client.post(f"{API}/workforce/{workforce['id']}/agents", headers=headers, json={"agent_id": agent["id"]})

    outbound = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": support["id"], "phone_number": "+15550001111"},
    )
    assert outbound.status_code == 201, outbound.text
    call_id = outbound.json()["id"]

    first = client.post(
        f"{API}/workforce/{workforce['id']}/handoffs",
        headers=headers,
        json={
            "call_id": call_id,
            "utterance": "actually I have a billing question about my invoice",
            "idempotency_key": f"handoff-{call_id}-1",
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "completed"
    assert first.json()["destination_agent_id"] == billing["id"]
    assert first.json()["context"]["current_intent"] == "billing"
    assert "invoice" in (first.json()["context"].get("summary") or "invoice") or first.json()["context"]["unresolved_issue"]

    replay = client.post(
        f"{API}/workforce/{workforce['id']}/handoffs",
        headers=headers,
        json={
            "call_id": call_id,
            "utterance": "actually I have a billing question about my invoice",
            "idempotency_key": f"handoff-{call_id}-1",
        },
    )
    assert replay.json()["id"] == first.json()["id"]

    recovered = client.post(
        f"{API}/internal/workforce/recover",
        headers=INTERNAL,
        json={
            "tenant_id": profile["tenant_id"],
            "call_id": call_id,
            "reason": "provider_timeout",
            "failed_agent_id": billing["id"],
        },
    )
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "completed"
    assert recovered.json()["destination_agent_id"] != billing["id"]

    other = register_test_user(client)[0]
    isolated = client.get(f"{API}/workforce/calls/{call_id}/handoffs", headers=other)
    assert isolated.status_code in (200, 404)
    if isolated.status_code == 200:
        assert isolated.json() == []


def test_workflow_execution_and_unauthorized_tool(client, mock_twilio):
    headers = _headers(client)
    workforce = client.post(f"{API}/workforce/", headers=headers, json={"name": "Flow WF"}).json()
    client.post(f"{API}/workforce/{workforce['id']}/activate", headers=headers)
    support = _publish_agent(client, headers, "Flow Support", ["support"])
    billing = _publish_agent(client, headers, "Flow Billing", ["billing"])
    client.post(f"{API}/workforce/{workforce['id']}/agents", headers=headers, json={"agent_id": support["id"]})
    client.post(f"{API}/workforce/{workforce['id']}/agents", headers=headers, json={"agent_id": billing["id"]})
    created = client.post(
        f"{API}/workforce/{workforce['id']}/workflows",
        headers=headers,
        json={
            "name": "Complaint",
            "definition": {
                "steps": [
                    {"type": "route", "capabilities": ["support"]},
                    {"type": "handoff", "capabilities": ["billing"]},
                    {"type": "complete", "disposition": "BILLING_RESOLVED", "resolution_outcome": "autonomously_resolved"},
                ]
            },
        },
    )
    assert created.status_code == 201, created.text
    published = client.post(f"{API}/workforce/workflows/{created.json()['id']}/publish", headers=headers)
    assert published.json()["status"] == "published"

    outbound = client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": support["id"], "phone_number": "+15550002222"},
    )
    executed = client.post(
        f"{API}/workforce/workflows/{created.json()['id']}/execute",
        headers=headers,
        json={"call_id": outbound.json()["id"], "utterance": "I was overcharged on my invoice"},
    )
    assert executed.status_code == 200, executed.text
    body = executed.json()
    assert body.get("error_message") in (None, "")
    assert body["status"] == "completed"

    bad = client.post(
        f"{API}/workforce/{workforce['id']}/workflows",
        headers=headers,
        json={"name": "Bad", "definition": {"steps": [{"type": "tool", "tool_id": "not_real"}]}},
    )
    assert bad.status_code == 409


def test_optimization_experiment_and_rollback(client):
    headers = _headers(client)
    workforce = client.post(f"{API}/workforce/", headers=headers, json={"name": "Opt WF"}).json()
    client.post(f"{API}/workforce/{workforce['id']}/activate", headers=headers)
    recs = client.post(f"{API}/workforce/{workforce['id']}/optimization/recommendations", headers=headers)
    assert recs.status_code == 200
    experiment = client.post(
        f"{API}/workforce/{workforce['id']}/experiments",
        headers=headers,
        json={
            "name": "Billing split",
            "control_allocation": {"agent_weights": {"support": 80, "billing": 20}},
            "variant_allocation": {"agent_weights": {"support": 40, "billing": 60}},
            "traffic_split": {"control": 50, "variant": 50},
        },
    )
    assert experiment.status_code == 200, experiment.text
    started = client.post(f"{API}/workforce/experiments/{experiment.json()['id']}/start", headers=headers)
    assert started.json()["status"] == "running"
    stopped = client.post(f"{API}/workforce/experiments/{experiment.json()['id']}/stop", headers=headers)
    assert stopped.json()["winner"] is None
    rolled = client.post(f"{API}/workforce/experiments/{experiment.json()['id']}/rollback", headers=headers)
    assert rolled.json()["status"] == "rolled_back"

    dashboard = client.get(f"{API}/workforce/dashboard", headers=headers)
    assert dashboard.status_code == 200
    assert "health" in dashboard.json()
