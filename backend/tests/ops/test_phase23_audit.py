"""Phase 23 remaining production audit coverage."""

from __future__ import annotations

import pytest

from app.modules.calls.state_machine import TERMINAL_STATUSES
from app.core.security.secrets import validate_runtime_secrets
from tests.conftest import API, INTERNAL_HEADERS, register_test_user


def test_voicemail_no_answer_and_disconnected_are_terminal_for_campaign_queue():
    assert {"voicemail", "no_answer", "disconnected", "completed", "failed", "cancelled"} <= TERMINAL_STATUSES


def test_production_rejects_app_debug():
    with pytest.raises(RuntimeError, match="APP_DEBUG"):
        validate_runtime_secrets(
            app_env="production",
            jwt_secret="a" * 32,
            internal_api_key="long-enough-internal-key",
            cors_origins=["https://app.example"],
            app_debug=True,
        )


def test_exceptional_fallback_without_call_id_fails(client):
    headers, _ = register_test_user(client)
    profile = client.get(f"{API}/users/me", headers=headers).json()
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Fallback Campaign", "fallback_enabled": True},
    )
    assert campaign.status_code == 201, campaign.text
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Fallback Agent"}).json()
    client.put(
        f"{API}/agents/{agent['id']}/tools/exceptional_fallback",
        headers=headers,
        json={"enabled": True},
    )
    result = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile["tenant_id"],
            "agent_id": agent["id"],
            "campaign_id": campaign.json()["id"],
            "tool_id": "exceptional_fallback",
            "arguments": {"reason": "stuck"},
        },
    )
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["success"] is False
    assert body.get("status") in {"escalation_failed", "fallback_disabled", "unauthorized"}


def test_cross_tenant_isolation_for_core_resources(client):
    headers_a, _ = register_test_user(client)
    headers_b, _ = register_test_user(client)
    profile_a = client.get(f"{API}/users/me", headers=headers_a).json()
    token_a = headers_a["Authorization"].split(" ", 1)[1]

    customer = client.post(
        f"{API}/customers",
        headers=headers_a,
        json={"phone_number": "+15555550999", "display_name": "Tenant A Customer"},
    )
    assert customer.status_code == 201, customer.text
    customer_id = customer.json()["id"]

    journey = client.post(
        f"{API}/customers/{customer_id}/journeys",
        headers=headers_a,
        json={
            "journey_type": "lead_nurture",
            "objective": "nurture",
            "execute": False,
            "suggested_steps": [{"step_type": "wait", "input": {"delay_seconds": 3600}}],
        },
    )
    assert journey.status_code == 201, journey.text
    journey_id = journey.json()["id"]

    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers_a,
        json={"name": "Tenant A Isolated Campaign"},
    )
    assert campaign.status_code == 201, campaign.text
    campaign_id = campaign.json()["id"]

    workflow = client.post(
        f"{API}/operations/workflows",
        headers=headers_a,
        json={
            "customer_request": "Please create a follow-up support request about my invoice.",
            "idempotency_key": "phase23-isolation",
            "execute": True,
        },
    )
    assert workflow.status_code == 201, workflow.text
    workflow_id = workflow.json()["id"]

    document = client.post(
        f"{API}/documents/",
        headers=headers_a,
        files={"file": ("policy.txt", b"Tenant A secret knowledge", "text/plain")},
    )
    assert document.status_code in {201, 200}, document.text
    document_id = document.json()["id"]

    client.post(f"{API}/billing/subscription/cancel", headers=headers_a)

    assert client.get(f"{API}/customers/{customer_id}", headers=headers_b).status_code == 404
    assert client.get(f"{API}/customers/journeys/{journey_id}", headers=headers_b).status_code == 404
    assert client.get(f"{API}/campaigns/{campaign_id}", headers=headers_b).status_code == 404
    assert client.get(f"{API}/operations/workflows/{workflow_id}", headers=headers_b).status_code == 404
    assert client.get(f"{API}/documents/{document_id}", headers=headers_b).status_code == 404

    listed_campaigns = client.get(f"{API}/campaigns/", headers=headers_b).json()
    assert all(item["id"] != campaign_id for item in listed_campaigns["items"])

    listed_workflows = client.get(f"{API}/operations/workflows", headers=headers_b).json()
    assert all(item["id"] != workflow_id for item in listed_workflows["items"])

    listed_docs = client.get(f"{API}/documents/", headers=headers_b).json()
    assert all(item["id"] != document_id for item in listed_docs)

    listed_customers = client.get(f"{API}/customers", headers=headers_b).json()
    assert all(item["id"] != customer_id for item in listed_customers["items"])

    sub_a = client.get(f"{API}/billing/subscription", headers=headers_a).json()
    sub_b = client.get(f"{API}/billing/subscription", headers=headers_b).json()
    assert sub_a["id"] != sub_b["id"]
    assert sub_a["status"] == "cancelled"
    assert sub_b["status"] == "trialing"

    other_profile = client.get(f"{API}/users/me", headers=headers_b).json()
    client.cookies.clear()
    with pytest.raises(Exception):
        with client.websocket_connect(
            f"{API}/ws/calls/{other_profile['tenant_id']}?token={token_a}"
        ):
            pass
    assert profile_a["tenant_id"] != other_profile["tenant_id"]
