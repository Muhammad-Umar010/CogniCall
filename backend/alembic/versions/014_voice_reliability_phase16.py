"""Phase 16: production voice reliability, versions, optimization, knowledge gaps."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "014_voice_reliability_phase16"
down_revision = "013_voice_sessions_phase15"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("voice_sessions", sa.Column("last_event_id", sa.String(100), nullable=True))
    op.add_column("voice_sessions", sa.Column("provider_state", JSONB(), nullable=True))
    op.add_column("voice_sessions", sa.Column("retry_state", JSONB(), nullable=True))
    op.add_column(
        "voice_sessions",
        sa.Column("recovery_status", sa.String(40), nullable=True),
    )
    op.add_column("voice_sessions", sa.Column("checkpoint_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("voice_sessions", sa.Column("facts", JSONB(), nullable=True))
    op.add_column("voice_sessions", sa.Column("active_providers", JSONB(), nullable=True))

    op.add_column("calls", sa.Column("agent_version_id", UUID(as_uuid=True), nullable=True))
    op.add_column("calls", sa.Column("experiment_variant", sa.String(50), nullable=True))
    op.add_column("campaigns", sa.Column("experiment_config", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("optimization_policy", JSONB(), nullable=True))
    op.add_column(
        "agents",
        sa.Column("current_version", sa.Integer(), nullable=False, server_default="0"),
    )

    op.add_column("agent_action_logs", sa.Column("execution_id", UUID(as_uuid=True), nullable=True))
    op.add_column("agent_action_logs", sa.Column("arguments_hash", sa.String(64), nullable=True))
    op.add_column("agent_action_logs", sa.Column("duration_ms", sa.Integer(), nullable=True))
    op.add_column("agent_action_logs", sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("agent_action_logs", sa.Column("error_category", sa.String(50), nullable=True))

    op.create_table(
        "circuit_breakers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column("dependency", sa.String(80), nullable=False),
        sa.Column("state", sa.String(20), nullable=False, server_default="closed"),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failure_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "dependency", name="uq_circuit_breakers_tenant_dep"),
    )
    op.create_index("ix_circuit_breakers_tenant_state", "circuit_breakers", ["tenant_id", "state"])

    op.create_table(
        "provider_health",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("status", sa.String(40), nullable=False, server_default="unknown"),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "provider", "category", name="uq_provider_health_tenant"),
    )

    op.create_table(
        "voice_reliability_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("dedup_key", name="uq_voice_reliability_events_dedup"),
    )
    op.create_index(
        "ix_voice_reliability_events_tenant_created",
        "voice_reliability_events",
        ["tenant_id", "created_at"],
    )

    op.create_table(
        "agent_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("config_hash", sa.String(64), nullable=False),
        sa.Column("snapshot", JSONB(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("agent_id", "version_number", name="uq_agent_versions_number"),
    )
    op.create_index("ix_agent_versions_tenant_agent", "agent_versions", ["tenant_id", "agent_id"])
    op.create_foreign_key(
        "fk_calls_agent_version_id",
        "calls",
        "agent_versions",
        ["agent_version_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "agent_performance_scores",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_id", UUID(as_uuid=True), sa.ForeignKey("agent_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("metrics", JSONB(), nullable=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_agent_performance_tenant_agent", "agent_performance_scores", ["tenant_id", "agent_id"])

    op.create_table(
        "optimization_recommendations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("recommendation", sa.Text(), nullable=False),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column("proposed_change", JSONB(), nullable=True),
        sa.Column("expected_impact", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("auto_applied", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_optimization_recs_tenant_status",
        "optimization_recommendations",
        ["tenant_id", "status"],
    )

    op.create_table(
        "knowledge_gaps",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("reason", sa.String(50), nullable=False),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_knowledge_gaps_tenant", "knowledge_gaps", ["tenant_id", "reason"])


def downgrade() -> None:
    op.drop_constraint("fk_calls_agent_version_id", "calls", type_="foreignkey")
    op.drop_table("knowledge_gaps")
    op.drop_table("optimization_recommendations")
    op.drop_table("agent_performance_scores")
    op.drop_table("agent_versions")
    op.drop_table("voice_reliability_events")
    op.drop_table("provider_health")
    op.drop_table("circuit_breakers")
    op.drop_column("agent_action_logs", "error_category")
    op.drop_column("agent_action_logs", "retry_count")
    op.drop_column("agent_action_logs", "duration_ms")
    op.drop_column("agent_action_logs", "arguments_hash")
    op.drop_column("agent_action_logs", "execution_id")
    op.drop_column("agents", "current_version")
    op.drop_column("campaigns", "optimization_policy")
    op.drop_column("campaigns", "experiment_config")
    op.drop_column("calls", "experiment_variant")
    op.drop_column("calls", "agent_version_id")
    op.drop_column("voice_sessions", "active_providers")
    op.drop_column("voice_sessions", "facts")
    op.drop_column("voice_sessions", "checkpoint_at")
    op.drop_column("voice_sessions", "recovery_status")
    op.drop_column("voice_sessions", "retry_state")
    op.drop_column("voice_sessions", "provider_state")
    op.drop_column("voice_sessions", "last_event_id")
