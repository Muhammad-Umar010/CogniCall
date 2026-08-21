"""Database schema and connectivity tests."""

import asyncio

from sqlalchemy import text

from app.core.database.session import engine
from app.core.redis.client import get_redis

EXPECTED_TABLES = {
    "tenants",
    "users",
    "agents",
    "calls",
    "documents",
    "document_chunks",
    "subscriptions",
    "integrations",
    "audit_logs",
    "handoff_queue",
    "alembic_version",
    "subscription_events",
    "crm_integrations",
    "crm_contact_links",
    "crm_sync_jobs",
}

EXPECTED_INDEXES = {
    "ix_users_tenant_id",
    "ix_agents_tenant_id",
    "ix_calls_tenant_id",
    "ix_calls_tenant_created_at",
    "ix_documents_tenant_id",
    "ix_integrations_tenant_id",
    "ix_subscription_events_tenant_id",
    "ix_crm_integrations_tenant_id",
    "ix_crm_contact_links_tenant_phone",
    "ix_crm_sync_jobs_tenant_call",
}

EXPECTED_CONSTRAINTS = {
    "uq_integrations_tenant_provider",
    "uq_subscription_events_provider_event_id",
    "uq_crm_integrations_tenant_provider",
    "uq_crm_sync_jobs_tenant_call_integration",
}


async def _verify_database_schema() -> None:
    async with engine.connect() as conn:
        tables = {
            row[0]
            for row in (await conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )).fetchall()
        }
        indexes = {
            row[0]
            for row in (await conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
            )).fetchall()
        }
        constraints = {
            row[0]
            for row in (await conn.execute(
                text("SELECT conname FROM pg_constraint WHERE contype = 'u'")
            )).fetchall()
        }
        version = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()

    missing_tables = EXPECTED_TABLES - tables
    missing_indexes = EXPECTED_INDEXES - indexes
    missing_constraints = EXPECTED_CONSTRAINTS - constraints

    assert not missing_tables, f"Missing tables: {missing_tables}"
    assert not missing_indexes, f"Missing indexes: {missing_indexes}"
    assert not missing_constraints, f"Missing constraints: {missing_constraints}"
    assert version == "010_crm_integrations_phase11"


def test_database_schema_and_migrations():
    asyncio.run(_verify_database_schema())


def test_redis_connectivity():
    async def _ping():
        redis = await get_redis()
        assert await redis.ping() is True

    asyncio.run(_ping())
