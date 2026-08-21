"""Incremental campaign statistics — avoid full-table scans on every dashboard request."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CampaignStatistics
from app.modules.campaigns.dispositions import SUCCESS_DISPOSITIONS, normalize_disposition


async def get_or_create_stats(
    db: AsyncSession, *, tenant_id: UUID, campaign_id: UUID
) -> CampaignStatistics:
    result = await db.execute(
        select(CampaignStatistics).where(
            CampaignStatistics.tenant_id == tenant_id,
            CampaignStatistics.campaign_id == campaign_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is not None:
        return row
    row = CampaignStatistics(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        campaign_id=campaign_id,
        dispositions={},
    )
    db.add(row)
    await db.flush()
    return row


async def record_call_attempt(db: AsyncSession, *, tenant_id: UUID, campaign_id: UUID) -> None:
    stats = await get_or_create_stats(db, tenant_id=tenant_id, campaign_id=campaign_id)
    stats.total_calls += 1
    stats.attempted_calls += 1
    stats.updated_at = datetime.now(UTC)


async def record_call_finished(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    campaign_id: UUID,
    status: str,
    disposition: str | None,
    duration_seconds: int | None,
    answered: bool,
) -> None:
    stats = await get_or_create_stats(db, tenant_id=tenant_id, campaign_id=campaign_id)
    if answered:
        stats.answered_calls += 1
    if status == "completed":
        stats.completed_calls += 1
    if status == "failed":
        stats.failed_calls += 1
    code = normalize_disposition(disposition) if disposition else None
    if code == "NO_ANSWER":
        stats.no_answer_calls += 1
    if code in SUCCESS_DISPOSITIONS:
        stats.successful_outcomes += 1
        stats.objective_completions += 1
    elif code:
        stats.failed_outcomes += 1
    if duration_seconds:
        stats.total_duration_seconds += int(duration_seconds)
    if code:
        current = dict(stats.dispositions or {})
        current[code] = int(current.get(code) or 0) + 1
        stats.dispositions = current
    stats.updated_at = datetime.now(UTC)


async def record_tool_result(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    campaign_id: UUID,
    tool_id: str,
    success: bool,
) -> None:
    stats = await get_or_create_stats(db, tenant_id=tenant_id, campaign_id=campaign_id)
    stats.tool_attempts += 1
    if success:
        stats.tool_successes += 1
    if tool_id == "knowledge_search":
        stats.knowledge_retrievals += 1
        if success:
            stats.knowledge_hits += 1
    stats.updated_at = datetime.now(UTC)
