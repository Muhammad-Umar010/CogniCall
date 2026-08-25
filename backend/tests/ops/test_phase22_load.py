"""Controlled concurrency checks. Results are measured, not invented."""

from __future__ import annotations

import asyncio
import time

import pytest


@pytest.mark.asyncio
async def test_concurrent_health_and_ready(async_client):
    started = time.perf_counter()
    health_results, ready_results = await asyncio.gather(
        asyncio.gather(*[async_client.get("/health") for _ in range(20)]),
        asyncio.gather(*[async_client.get("/ready") for _ in range(20)]),
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    assert all(item.status_code == 200 for item in health_results)
    assert all(item.status_code in {200, 503} for item in ready_results)
    assert elapsed_ms < 30_000
