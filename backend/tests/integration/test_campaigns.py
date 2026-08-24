"""Phase 13 campaigns, tools, practice, and workforce tests."""

from tests.conftest import API, INTERNAL_HEADERS, register_test_user


def _second_tenant(client):
    return register_test_user(client)


def test_campaign_crud_and_lifecycle(client):
    headers, _ = register_test_user(client)
    created = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Support Campaign", "mode": "both", "fallback_enabled": False},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "draft"
    assert body["fallback_enabled"] is False
    campaign_id = body["id"]

    listing = client.get(f"{API}/campaigns/", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Resolver"}).json()
    assigned = client.post(
        f"{API}/campaigns/{campaign_id}/agents",
        headers=headers,
        json={"agent_id": agent["id"], "is_primary": True},
    )
    assert assigned.status_code == 201

    activate = client.post(f"{API}/campaigns/{campaign_id}/activate", headers=headers)
    assert activate.status_code == 200
    assert activate.json()["status"] == "running"

    paused = client.post(f"{API}/campaigns/{campaign_id}/pause", headers=headers)
    assert paused.json()["status"] == "paused"


def test_campaign_tenant_isolation(client):
    headers_a, _ = register_test_user(client)
    headers_b, _ = register_test_user(client)
    created = client.post(
        f"{API}/campaigns/",
        headers=headers_a,
        json={"name": "Tenant A Campaign"},
    )
    campaign_id = created.json()["id"]
    other = client.get(f"{API}/campaigns/{campaign_id}", headers=headers_b)
    assert other.status_code == 404


def test_agent_tools_catalog_and_authorization(client):
    headers, _ = register_test_user(client)
    catalog = client.get(f"{API}/agents/tools/catalog", headers=headers)
    assert catalog.status_code == 200
    ids = {item["id"] for item in catalog.json()}
    assert "knowledge_search" in ids
    assert "exceptional_fallback" in ids

    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Tool Agent"}).json()
    tools = client.get(f"{API}/agents/{agent['id']}/tools", headers=headers)
    assert tools.status_code == 200
    enabled = {item["tool_id"]: item["enabled"] for item in tools.json()}
    assert enabled["knowledge_search"] is True
    assert enabled["exceptional_fallback"] is False

    updated = client.put(
        f"{API}/agents/{agent['id']}/tools/crm_lookup",
        headers=headers,
        json={"enabled": False},
    )
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False


def test_practice_session_isolated_from_calls(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Practice Agent"}).json()
    session = client.post(
        f"{API}/practice/sessions",
        headers=headers,
        json={"agent_id": agent["id"]},
    )
    assert session.status_code == 201, session.text
    assert session.json()["status"] == "active"
    session_id = session.json()["id"]

    turn = client.post(
        f"{API}/practice/sessions/{session_id}/turns",
        headers=headers,
        json={"message": "I need a refund"},
    )
    assert turn.status_code in (200, 503)

    calls = client.get(f"{API}/calls/", headers=headers)
    assert calls.status_code == 200
    assert calls.json()["total"] == 0

    evaluate = client.post(f"{API}/practice/sessions/{session_id}/evaluate", headers=headers)
    assert evaluate.status_code in (200, 409, 503)
    if evaluate.status_code == 200:
        assert evaluate.json()["status"] in ("completed", "configuration_required")


def test_campaign_contacts_and_analytics(client):
    headers, _ = register_test_user(client)
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Outbound List"},
    ).json()
    contact = client.post(
        f"{API}/campaigns/{campaign['id']}/contacts",
        headers=headers,
        json={"name": "Ada", "phone_number": "+15551234567"},
    )
    assert contact.status_code == 201, contact.text
    analytics = client.get(f"{API}/campaigns/{campaign['id']}/analytics", headers=headers)
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["autonomous_resolution_rate"] == 0
    assert body["contact_count"] == 1
    workforce = client.get(f"{API}/analytics/workforce", headers=headers)
    assert workforce.status_code == 200
    assert "autonomous_resolution_rate" in workforce.json()


def test_internal_tool_unknown_and_unauthorized(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Auth Agent"}).json()
    profile = client.get(f"{API}/users/me", headers=headers).json()
    result = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile["tenant_id"],
            "agent_id": agent["id"],
            "tool_id": "not_a_real_tool",
            "arguments": {},
        },
    )
    assert result.status_code == 200
    assert result.json()["success"] is False

    client.put(
        f"{API}/agents/{agent['id']}/tools/exceptional_fallback",
        headers=headers,
        json={"enabled": False},
    )
    fallback = client.post(
        f"{API}/internal/tools/execute",
        headers=INTERNAL_HEADERS,
        json={
            "tenant_id": profile["tenant_id"],
            "agent_id": agent["id"],
            "tool_id": "exceptional_fallback",
            "arguments": {"reason": "unsure"},
        },
    )
    assert fallback.status_code == 200
    assert fallback.json()["success"] is False
    assert fallback.json()["status"] in ("unauthorized", "fallback_disabled")


def test_check_operating_hours_real_result(client):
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
    body = result.json()
    assert body["success"] is True
    assert body["verified"] is True
