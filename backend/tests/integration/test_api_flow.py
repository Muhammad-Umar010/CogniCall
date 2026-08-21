"""Integration tests for core API flows."""

from tests.conftest import API, register_test_user


def test_protected_endpoint_without_auth(client):
    response = client.get(f"{API}/users/me")
    assert response.status_code == 401


def test_register_login_and_profile(client):
    headers, email = register_test_user(client)

    login = client.post(
        f"{API}/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()

    profile = client.get(f"{API}/users/me", headers=headers)
    assert profile.status_code == 200
    body = profile.json()
    assert body["email"] == email
    assert body["role"] == "owner"

    tenant = client.get(f"{API}/tenants/me", headers=headers)
    assert tenant.status_code == 200
    assert tenant.json()["name"] == "Test Org"


def test_agent_crud(client):
    headers, _ = register_test_user(client)

    create = client.post(
        f"{API}/agents/",
        headers=headers,
        json={"name": "Support Agent", "description": "Handles support calls"},
    )
    assert create.status_code == 201
    agent_id = create.json()["id"]

    listing = client.get(f"{API}/agents/", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    updated = client.put(
        f"{API}/agents/{agent_id}",
        headers=headers,
        json={"is_active": True},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is True

    deleted = client.delete(f"{API}/agents/{agent_id}", headers=headers)
    assert deleted.status_code == 204


def test_analytics_empty_data(client):
    headers, _ = register_test_user(client)
    response = client.get(f"{API}/analytics/overview", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_calls"] == 0
    assert body["active_agents"] == 0


def test_billing_plans(client):
    headers, _ = register_test_user(client)
    response = client.get(f"{API}/billing/plans", headers=headers)
    assert response.status_code == 200
    plans = response.json()
    assert len(plans) >= 1
    assert plans[0]["id"] == "standard"
    assert plans[0]["price_cents"] == 9999


def test_integrations_list(client):
    headers, _ = register_test_user(client)
    response = client.get(f"{API}/integrations/", headers=headers)
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 1
    assert all(item["is_connected"] is False for item in items)


def test_calls_list_empty(client):
    headers, _ = register_test_user(client)
    response = client.get(f"{API}/calls/", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == []
