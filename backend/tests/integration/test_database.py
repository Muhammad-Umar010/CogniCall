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
        "campaigns",
        "campaign_agent_assignments",
        "campaign_knowledge_links",
        "campaign_call_settings",
        "campaign_contacts",
        "agent_tools",
        "agent_action_logs",
        "agent_practice_sessions",
        "agent_evaluations",
        "campaign_phone_numbers",
        "campaign_events",
        "campaign_statistics",
        "voice_sessions",
        "circuit_breakers",
        "provider_health",
        "voice_reliability_events",
        "agent_versions",
        "agent_performance_scores",
        "optimization_recommendations",
        "knowledge_gaps",
        "call_quality_records",
        "optimization_experiments",
        "operational_incidents",
        "call_cost_records",
        "workforces",
        "workforce_agents",
        "agent_capabilities",
        "routing_rules",
        "routing_decisions",
        "agent_handoffs",
        "conversation_contexts",
        "workforce_workflows",
        "workflow_versions",
        "workflow_executions",
        "workforce_events",
        "workforce_statistics",
        "workforce_experiments",
        "autonomous_workflows",
        "autonomous_workflow_steps",
        "autonomous_workflow_events",
        "autonomous_workflow_actions",
        "customers",
        "customer_lifecycles",
        "customer_lifecycle_events",
        "customer_memories",
        "customer_preferences",
        "customer_journeys",
        "customer_journey_steps",
        "customer_followups",
        "customer_interactions",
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
    "ix_campaigns_tenant_id",
    "ix_campaign_contacts_tenant_campaign",
    "ix_campaign_contacts_queue",
    "ix_agent_tools_tenant_agent",
    "ix_campaign_phone_numbers_campaign",
    "ix_campaign_events_campaign_created",
    "ix_campaign_statistics_tenant",
    "ix_calls_campaign_disposition",
    "ix_calls_campaign_status",
    "ix_calls_tenant_conversation_state",
    "ix_voice_sessions_tenant_call",
    "ix_voice_sessions_tenant_state",
    "ix_circuit_breakers_tenant_state",
    "ix_voice_reliability_events_tenant_created",
    "ix_agent_versions_tenant_agent",
    "ix_agent_performance_tenant_agent",
    "ix_optimization_recs_tenant_status",
    "ix_knowledge_gaps_tenant",
    "ix_agent_versions_tenant_status",
    "ix_call_quality_tenant_created",
    "ix_call_quality_tenant_agent",
    "ix_optimization_experiments_tenant_status",
    "ix_operational_incidents_tenant_status",
    "ix_call_cost_tenant_created",
    "ix_workforces_tenant_id",
    "ix_workforces_tenant_status",
    "ix_workforce_agents_tenant_workforce",
    "ix_agent_capabilities_tenant_agent",
    "ix_routing_rules_tenant_workforce",
    "ix_routing_decisions_tenant_created",
    "ix_agent_handoffs_tenant_call",
    "ix_conversation_contexts_tenant_call",
    "ix_workforce_events_tenant_created",
    "ix_workforce_statistics_tenant",
    "ix_autonomous_workflows_tenant_status",
    "ix_autonomous_workflow_steps_tenant_workflow",
    "ix_autonomous_workflow_events_tenant_created",
    "ix_customers_tenant_id",
    "ix_customers_tenant_phone",
    "ix_customer_lifecycles_tenant_state",
    "ix_customer_lifecycle_events_customer",
    "ix_customer_memories_tenant_customer",
    "ix_customer_preferences_tenant",
    "ix_customer_journeys_tenant_status",
    "ix_customer_journeys_tenant_customer",
    "ix_customer_journeys_scheduled",
    "ix_customer_journey_steps_journey",
    "ix_customer_followups_tenant_status",
    "ix_customer_followups_due",
    "ix_customer_interactions_tenant_customer",
}

EXPECTED_CONSTRAINTS = {
    "uq_integrations_tenant_provider",
    "uq_subscription_events_provider_event_id",
    "uq_crm_integrations_tenant_provider",
    "uq_crm_sync_jobs_tenant_call_integration",
    "uq_campaigns_tenant_name",
    "uq_campaign_agent_assignment",
    "uq_campaign_knowledge_document",
    "uq_campaign_contacts_phone",
    "uq_agent_tools_agent_tool",
    "uq_campaign_phone_numbers_tenant_phone",
    "uq_campaign_events_dedup_key",
    "uq_campaign_statistics_campaign",
    "uq_voice_sessions_call",
    "uq_circuit_breakers_tenant_dep",
    "uq_provider_health_tenant",
    "uq_voice_reliability_events_dedup",
    "uq_agent_versions_number",
    "uq_call_quality_records_call",
    "uq_call_cost_records_call",
    "uq_workforces_tenant_name",
    "uq_workforce_agents_membership",
    "uq_agent_capabilities_agent_cap",
    "uq_agent_handoffs_idempotency",
    "uq_workforce_workflows_name",
    "uq_workflow_versions_number",
    "uq_workforce_events_dedup_key",
    "uq_workforce_statistics_workforce",
    "uq_autonomous_workflows_idempotency",
    "uq_autonomous_workflow_steps_seq",
    "uq_autonomous_workflow_steps_idempotency",
    "uq_autonomous_workflow_events_dedup",
    "uq_autonomous_workflow_actions_idempotency",
    "uq_customers_tenant_phone",
    "uq_customer_lifecycles_customer",
    "uq_customer_lifecycle_events_dedup",
    "uq_customer_memories_key",
    "uq_customer_preferences_customer",
    "uq_customer_journeys_idempotency",
    "uq_customer_journey_steps_seq",
    "uq_customer_journey_steps_idempotency",
    "uq_customer_followups_idempotency",
    "uq_customer_interactions_dedup",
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
    assert version == "018_phase20_lifecycle"


def test_database_schema_and_migrations():
    asyncio.run(_verify_database_schema())


def test_redis_connectivity():
    async def _ping():
        redis = await get_redis()
        assert await redis.ping() is True

    asyncio.run(_ping())
