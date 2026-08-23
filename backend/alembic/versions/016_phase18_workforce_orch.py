"""Phase 18: enterprise AI workforce orchestration."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "016_phase18_workforce_orch"
down_revision = "015_phase17_workforce_intel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("capabilities", JSONB(), nullable=True))
    op.add_column("agents", sa.Column("supported_languages", JSONB(), nullable=True))
    op.add_column("agents", sa.Column("knowledge_domains", JSONB(), nullable=True))
    op.add_column(
        "agents",
        sa.Column("max_concurrency", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "agents",
        sa.Column("availability", sa.String(30), nullable=False, server_default="available"),
    )
    op.add_column(
        "agents",
        sa.Column("routing_priority", sa.Integer(), nullable=False, server_default="50"),
    )

    op.create_table(
        "workforces",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("routing_config", JSONB(), nullable=True),
        sa.Column("performance_config", JSONB(), nullable=True),
        sa.Column("fallback_policy", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "name", name="uq_workforces_tenant_name"),
    )
    op.create_index("ix_workforces_tenant_id", "workforces", ["tenant_id"])
    op.create_index("ix_workforces_tenant_status", "workforces", ["tenant_id", "status"])

    op.add_column(
        "campaigns",
        sa.Column("workforce_id", UUID(as_uuid=True), sa.ForeignKey("workforces.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column("workforce_id", UUID(as_uuid=True), sa.ForeignKey("workforces.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_calls_tenant_workforce", "calls", ["tenant_id", "workforce_id"])
    op.add_column(
        "optimization_recommendations",
        sa.Column("workforce_id", UUID(as_uuid=True), sa.ForeignKey("workforces.id", ondelete="SET NULL"), nullable=True),
    )

    op.create_table(
        "workforce_agents",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("max_concurrency", sa.Integer(), nullable=True),
        sa.Column("availability", sa.String(30), nullable=False, server_default="available"),
        sa.Column("campaign_compatibility", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workforce_id", "agent_id", name="uq_workforce_agents_membership"),
    )
    op.create_index("ix_workforce_agents_tenant_workforce", "workforce_agents", ["tenant_id", "workforce_id"])

    op.create_table(
        "agent_capabilities",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("capability", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("agent_id", "capability", name="uq_agent_capabilities_agent_cap"),
    )
    op.create_index("ix_agent_capabilities_tenant_agent", "agent_capabilities", ["tenant_id", "agent_id"])
    op.create_index("ix_agent_capabilities_capability", "agent_capabilities", ["tenant_id", "capability"])

    op.create_table(
        "routing_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("match", JSONB(), nullable=False),
        sa.Column("target_agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target_capability", sa.String(80), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_routing_rules_tenant_workforce", "routing_rules", ["tenant_id", "workforce_id"])

    op.create_table(
        "routing_decisions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column("conversation_id", sa.String(100), nullable=True),
        sa.Column("selected_agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("candidate_agents", JSONB(), nullable=True),
        sa.Column("intent", sa.String(100), nullable=True),
        sa.Column("required_capabilities", JSONB(), nullable=True),
        sa.Column("language", sa.String(20), nullable=True),
        sa.Column("routing_reason", sa.String(255), nullable=False, server_default="scored"),
        sa.Column("routing_rule_id", UUID(as_uuid=True), sa.ForeignKey("routing_rules.id", ondelete="SET NULL"), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("outcome", sa.String(40), nullable=False, server_default="selected"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_routing_decisions_tenant_created", "routing_decisions", ["tenant_id", "created_at"])
    op.create_index("ix_routing_decisions_tenant_call", "routing_decisions", ["tenant_id", "call_id"])

    op.create_table(
        "conversation_contexts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("current_intent", sa.String(100), nullable=True),
        sa.Column("customer_identifier", sa.String(255), nullable=True),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
        sa.Column("agent_state", JSONB(), nullable=True),
        sa.Column("previous_actions", JSONB(), nullable=True),
        sa.Column("tool_results", JSONB(), nullable=True),
        sa.Column("knowledge_refs", JSONB(), nullable=True),
        sa.Column("unresolved_issue", sa.Text(), nullable=True),
        sa.Column("authentication_state", JSONB(), nullable=True),
        sa.Column("disposition_context", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_conversation_contexts_tenant_call", "conversation_contexts", ["tenant_id", "call_id"])

    op.create_table(
        "agent_handoffs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("destination_agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="requested"),
        sa.Column(
            "context_id",
            UUID(as_uuid=True),
            sa.ForeignKey("conversation_contexts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.String(255), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("recovery_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_agent_handoffs_idempotency"),
    )
    op.create_index("ix_agent_handoffs_tenant_call", "agent_handoffs", ["tenant_id", "call_id"])
    op.create_index("ix_agent_handoffs_tenant_status", "agent_handoffs", ["tenant_id", "status"])

    op.create_table(
        "workforce_workflows",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("current_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workforce_id", "name", name="uq_workforce_workflows_name"),
    )
    op.create_index("ix_workforce_workflows_tenant", "workforce_workflows", ["tenant_id", "workforce_id"])

    op.create_table(
        "workflow_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforce_workflows.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("definition", JSONB(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workflow_id", "version", name="uq_workflow_versions_number"),
    )
    op.create_index("ix_workflow_versions_tenant_workflow", "workflow_versions", ["tenant_id", "workflow_id"])

    op.create_table(
        "workflow_executions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforce_workflows.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workflow_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="running"),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("state", JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_workflow_executions_tenant_status", "workflow_executions", ["tenant_id", "status"])

    op.create_table(
        "workforce_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("dedup_key", name="uq_workforce_events_dedup_key"),
    )
    op.create_index("ix_workforce_events_tenant_created", "workforce_events", ["tenant_id", "created_at"])

    op.create_table(
        "workforce_statistics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("routing_volume", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("routing_successes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("handoff_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("handoff_successes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recovery_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metrics", JSONB(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workforce_id", name="uq_workforce_statistics_workforce"),
    )
    op.create_index("ix_workforce_statistics_tenant", "workforce_statistics", ["tenant_id"])

    op.create_table(
        "workforce_experiments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workforce_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workforces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("control_allocation", JSONB(), nullable=False),
        sa.Column("variant_allocation", JSONB(), nullable=False),
        sa.Column("traffic_split", JSONB(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("sample_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metrics", JSONB(), nullable=True),
        sa.Column("winner", sa.String(40), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("previous_routing_config", JSONB(), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    )
    op.create_index("ix_workforce_experiments_tenant_status", "workforce_experiments", ["tenant_id", "status"])


def downgrade() -> None:
    op.drop_table("workforce_experiments")
    op.drop_table("workforce_statistics")
    op.drop_table("workforce_events")
    op.drop_table("workflow_executions")
    op.drop_table("workflow_versions")
    op.drop_table("workforce_workflows")
    op.drop_table("agent_handoffs")
    op.drop_table("conversation_contexts")
    op.drop_table("routing_decisions")
    op.drop_table("routing_rules")
    op.drop_table("agent_capabilities")
    op.drop_table("workforce_agents")
    op.drop_index("ix_calls_tenant_workforce", table_name="calls")
    op.drop_column("optimization_recommendations", "workforce_id")
    op.drop_column("calls", "workforce_id")
    op.drop_column("campaigns", "workforce_id")
    op.drop_table("workforces")
    op.drop_column("agents", "routing_priority")
    op.drop_column("agents", "availability")
    op.drop_column("agents", "max_concurrency")
    op.drop_column("agents", "knowledge_domains")
    op.drop_column("agents", "supported_languages")
    op.drop_column("agents", "capabilities")
