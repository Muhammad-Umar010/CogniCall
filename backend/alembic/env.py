"""Alembic migration environment."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config.settings import settings
from app.core.database.session import Base
from app.models import Agent, AuditLog, Call, Campaign, CrmContactLink, CrmIntegration, CrmSyncJob, Document, DocumentChunk, HandoffQueueItem, Integration, Subscription, SubscriptionEvent, Tenant, User  # noqa: F401
from app.models.enterprise import (  # noqa: F401
    AgentActionLog,
    AgentEvaluation,
    AgentPerformanceScore,
    AgentPracticeSession,
    AgentTool,
    AgentVersion,
    CallCostRecord,
    CallQualityRecord,
    CampaignAgentAssignment,
    CampaignCallSettings,
    CampaignContact,
    CampaignKnowledgeLink,
    CircuitBreaker,
    KnowledgeGap,
    OperationalIncident,
    OptimizationExperiment,
    OptimizationRecommendation,
    ProviderHealth,
    VoiceReliabilityEvent,
    VoiceSession,
    Workforce,
    WorkforceAgent,
    AgentCapability,
    RoutingRule,
    RoutingDecision,
    ConversationContext,
    AgentHandoff,
    WorkforceWorkflow,
    WorkflowVersion,
    WorkflowExecution,
    WorkforceEvent,
    WorkforceStatistics,
    WorkforceExperiment,
    AutonomousWorkflow,
    AutonomousWorkflowStep,
    AutonomousWorkflowEvent,
    AutonomousWorkflowAction,
    Customer,
    CustomerLifecycle,
    CustomerLifecycleEvent,
    CustomerMemory,
    CustomerPreference,
    CustomerJourney,
    CustomerJourneyStep,
    CustomerFollowup,
    CustomerInteraction,
)

config = context.config
config.set_main_option("sqlalchemy.url", str(settings.DATABASE_URL))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
