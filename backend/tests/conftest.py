"""Backend test suite."""

import os
import uuid

os.environ.setdefault("INTERNAL_API_KEY", "test-internal-key")
os.environ.setdefault("AUTH_RATE_LIMIT_DISABLED", "true")
os.environ.setdefault("JWT_SECRET_KEY", os.environ.get("JWT_SECRET_KEY") or "test-secret-key-phase21-not-for-prod")

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient

from app.core.config.settings import get_settings

get_settings.cache_clear()

from app.main import app

API = "/api/v1"
INTERNAL_HEADERS = {"X-Internal-Token": "test-internal-key"}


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
    from app.core.redis.client import reset_redis_client

    reset_redis_client()
    await engine.dispose()
