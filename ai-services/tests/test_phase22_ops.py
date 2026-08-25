"""Phase 22 AI-service operations tests."""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_health_and_ready_shape(client):
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    ready = await client.get("/ready")
    assert ready.status_code in {200, 503}
    body = ready.json()
    assert body["service"] == "cognicall-ai-services"
    assert "redis" in body["dependencies"]
    assert "password" not in ready.text.lower() or "cognicall_dev" not in ready.text


@pytest.mark.asyncio
async def test_request_id_echo(client):
    response = await client.get("/health", headers={"X-Request-ID": "ai-phase22"})
    assert response.headers.get("X-Request-ID") == "ai-phase22"
