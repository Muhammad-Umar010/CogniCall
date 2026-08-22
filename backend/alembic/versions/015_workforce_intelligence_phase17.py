"""Phase 17: call quality, version lifecycle, experiments, incidents, cost intelligence."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "015_phase17_workforce_intel"
down_revision = "014_voice_reliability_phase16"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "agent_versions",
        sa.Column("status", sa.String(30), nullable=False, server_default="published"),
    )
    op.add_column("agent_versions", sa.Column("created_by", UUID(as_uuid=True), nullable=True))
    op.add_column("agent_versions", sa.Column("creation_reason", sa.Text(), nullable=True))
    op.add_column("agent_versions", sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agent_versions", sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agent_versions", sa.Column("parent_version_id", UUID(as_uuid=True), nullable=True))
    op.add_column("agent_versions", sa.Column("previous_stable_id", UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_agent_versions_parent",
        "agent_versions",
        "agent_versions",
        ["parent_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_agent_versions_previous_stable",
        "agent_versions",
        "agent_versions",
        ["previous_stable_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_agent_versions_tenant_status", "agent_versions", ["tenant_id", "status"])

    op.add_column("optimization_recommendations", sa.Column("current_configuration", JSONB(), nullable=True))
    op.add_column(
        "optimization_recommendations",
        sa.Column("safety_class", sa.String(40), nullable=True),
    )
    op.add_column("optimization_recommendations", sa.Column("safety_result", JSONB(), nullable=True))
    op.add_column(
        "optimization_recommendations",
        sa.Column("rollback_version_id", UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "optimization_recommendations",
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("optimization_recommendations", sa.Column("rejected_reason", sa.Text(), nullable=True))
    op.create_foreign_key(
        "fk_optimization_recs_rollback_version",
        "optimization_recommendations",
        "agent_versions",
        ["rollback_version_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column("knowledge_gaps", sa.Column("knowledge_source", sa.String(255), nullable=True))
    op.add_column("knowledge_gaps", sa.Column("question_pattern", sa.String(255), nullable=True))
    op.add_column("knowledge_gaps", sa.Column("confidence", sa.Float(), nullable=True))
    op.add_column("knowledge_gaps", sa.Column("suggested_action", sa.Text(), nullable=True))
    op.add_column(
        "knowledge_gaps",
        sa.Column("status", sa.String(30), nullable=False, server_default="open"),
    )
    op.add_column("knowledge_gaps", sa.Column("source_evidence", JSONB(), nullable=True))
    op.create_index("ix_knowledge_gaps_tenant_pattern", "knowledge_gaps", ["tenant_id", "question_pattern"])

    op.create_table(
        "call_quality_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "call_id",
            UUID(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column("resolution_score", sa.Float(), nullable=True),
        sa.Column("accuracy_score", sa.Float(), nullable=True),
        sa.Column("compliance_score", sa.Float(), nullable=True),
        sa.Column("efficiency_score", sa.Float(), nullable=True),
        sa.Column("sentiment_score", sa.Float(), nullable=True),
        sa.Column("customer_sentiment", sa.String(20), nullable=True),
        sa.Column("agent_sentiment", sa.String(20), nullable=True),
        sa.Column("hallucination_detected", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("guardrail_violation", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("tool_accuracy", sa.Float(), nullable=True),
        sa.Column("knowledge_accuracy", sa.Float(), nullable=True),
        sa.Column("failure_category", sa.String(80), nullable=True),
        sa.Column("analysis_version", sa.String(50), nullable=False, server_default="quality-v1"),
        sa.Column("components", JSONB(), nullable=True),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("call_id", name="uq_call_quality_records_call"),
    )
    op.create_index("ix_call_quality_tenant_created", "call_quality_records", ["tenant_id", "created_at"])
    op.create_index("ix_call_quality_tenant_agent", "call_quality_records", ["tenant_id", "agent_id"])

    op.create_table(
        "optimization_experiments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "control_version_id",
            UUID(as_uuid=True),
            sa.ForeignKey("agent_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "variant_version_id",
            UUID(as_uuid=True),
            sa.ForeignKey("agent_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("traffic_allocation", JSONB(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sample_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metrics", JSONB(), nullable=True),
        sa.Column("winner", sa.String(40), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("safety_result", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_optimization_experiments_tenant_status",
        "optimization_experiments",
        ["tenant_id", "status"],
    )

    op.create_table(
        "operational_incidents",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("incident_type", sa.String(80), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("component", sa.String(80), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("automated_action", sa.Text(), nullable=True),
        sa.Column("recovery_status", sa.String(30), nullable=False, server_default="open"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("affected_agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "affected_campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_operational_incidents_tenant_status",
        "operational_incidents",
        ["tenant_id", "recovery_status"],
    )

    op.create_table(
        "call_cost_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "call_id",
            UUID(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("llm_usage", JSONB(), nullable=True),
        sa.Column("stt_usage", JSONB(), nullable=True),
        sa.Column("tts_usage", JSONB(), nullable=True),
        sa.Column("telephony_usage", JSONB(), nullable=True),
        sa.Column("tool_usage", JSONB(), nullable=True),
        sa.Column("estimated_cost", sa.Float(), nullable=True),
        sa.Column("successful_resolution", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cost_per_resolution", sa.Float(), nullable=True),
        sa.Column("pricing_mode", sa.String(20), nullable=False, server_default="unavailable"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("call_id", name="uq_call_cost_records_call"),
    )
    op.create_index("ix_call_cost_tenant_created", "call_cost_records", ["tenant_id", "created_at"])
    op.create_index("ix_call_cost_tenant_campaign", "call_cost_records", ["tenant_id", "campaign_id"])


def downgrade() -> None:
    op.drop_index("ix_call_cost_tenant_campaign", table_name="call_cost_records")
    op.drop_index("ix_call_cost_tenant_created", table_name="call_cost_records")
    op.drop_table("call_cost_records")
    op.drop_index("ix_operational_incidents_tenant_status", table_name="operational_incidents")
    op.drop_table("operational_incidents")
    op.drop_index("ix_optimization_experiments_tenant_status", table_name="optimization_experiments")
    op.drop_table("optimization_experiments")
    op.drop_index("ix_call_quality_tenant_agent", table_name="call_quality_records")
    op.drop_index("ix_call_quality_tenant_created", table_name="call_quality_records")
    op.drop_table("call_quality_records")
    op.drop_index("ix_knowledge_gaps_tenant_pattern", table_name="knowledge_gaps")
    op.drop_column("knowledge_gaps", "source_evidence")
    op.drop_column("knowledge_gaps", "status")
    op.drop_column("knowledge_gaps", "suggested_action")
    op.drop_column("knowledge_gaps", "confidence")
    op.drop_column("knowledge_gaps", "question_pattern")
    op.drop_column("knowledge_gaps", "knowledge_source")
    op.drop_constraint("fk_optimization_recs_rollback_version", "optimization_recommendations", type_="foreignkey")
    op.drop_column("optimization_recommendations", "rejected_reason")
    op.drop_column("optimization_recommendations", "validated_at")
    op.drop_column("optimization_recommendations", "rollback_version_id")
    op.drop_column("optimization_recommendations", "safety_result")
    op.drop_column("optimization_recommendations", "safety_class")
    op.drop_column("optimization_recommendations", "current_configuration")
    op.drop_index("ix_agent_versions_tenant_status", table_name="agent_versions")
    op.drop_constraint("fk_agent_versions_previous_stable", "agent_versions", type_="foreignkey")
    op.drop_constraint("fk_agent_versions_parent", "agent_versions", type_="foreignkey")
    op.drop_column("agent_versions", "previous_stable_id")
    op.drop_column("agent_versions", "parent_version_id")
    op.drop_column("agent_versions", "rolled_back_at")
    op.drop_column("agent_versions", "deployed_at")
    op.drop_column("agent_versions", "creation_reason")
    op.drop_column("agent_versions", "created_by")
    op.drop_column("agent_versions", "status")
