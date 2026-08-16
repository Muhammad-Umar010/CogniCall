"""Backend test suite."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient

from app.main import app

API = "/api/v1"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def register_test_user(client: TestClient) -> tuple[dict[str, str], str]:
    email = f"test-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        f"{API}/auth/register",
        json={
            "email": email,
            "password": "securepass123",
            "full_name": "Test User",
            "organization_name": "Test Org",
        },
    )
    assert response.status_code == 201, response.text
    tokens = response.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return headers, email


@pytest.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


@pytest.fixture(autouse=True)
async def _dispose_db_engine_after_test():
    """Reset async engine pool so sync TestClient tests do not poison async integration tests."""
    yield
    from app.core.database.session import engine

    await engine.dispose()
