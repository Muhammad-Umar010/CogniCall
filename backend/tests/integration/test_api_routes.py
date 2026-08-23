"""Integration tests for API health and routing."""


def test_api_v1_auth_login_requires_body(client):
    response = client.post("/api/v1/auth/login")
    assert response.status_code == 422


def test_api_v1_agents_requires_auth(client):
    response = client.get("/api/v1/agents/")
    assert response.status_code == 401


def test_api_v1_billing_requires_auth(client):
    response = client.get("/api/v1/billing/plans")
    assert response.status_code == 401


def test_api_v1_operations_requires_auth(client):
    response = client.get("/api/v1/operations/overview")
    assert response.status_code == 401
    response = client.get("/api/v1/optimization/recommendations")
    assert response.status_code == 401
    response = client.get("/api/v1/quality/summary")
    assert response.status_code == 401
    response = client.get("/api/v1/incidents")
    assert response.status_code == 401


def test_api_v1_workforce_requires_auth(client):
    response = client.get("/api/v1/workforce/")
    assert response.status_code == 401
    response = client.get("/api/v1/workforce/dashboard")
    assert response.status_code == 401


def test_api_v1_execution_workflows_requires_auth(client):
    response = client.get("/api/v1/operations/workflows")
    assert response.status_code == 401
    response = client.get("/api/v1/operations/workflows/statistics")
    assert response.status_code == 401


def test_api_v1_customers_requires_auth(client):
    response = client.get("/api/v1/customers")
    assert response.status_code == 401
    response = client.get("/api/v1/customers/statistics")
    assert response.status_code == 401
