"""Phase 13: campaigns, agent workforce config, tools, practice, contacts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "011_workforce_campaigns_phase13"
down_revision = "010_crm_integrations_phase11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("display_name", sa.String(255), nullable=True))
    op.add_column("agents", sa.Column("language", sa.String(20), nullable=False, server_default="en"))
    op.add_column("agents", sa.Column("personality", sa.Text(), nullable=True))
    op.add_column("agents", sa.Column("greeting", sa.Text(), nullable=True))
    op.add_column("agents", sa.Column("closing_behavior", sa.Text(), nullable=True))
    op.add_column("agents", sa.Column("conversation_style", sa.String(50), nullable=True))
    op.add_column("agents", sa.Column("business_rules", JSONB(), nullable=True))
    op.add_column("agents", sa.Column("operating_config", JSONB(), nullable=True))

    op.create_table(
        "campaigns",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column("country", sa.String(100), nullable=True),
        sa.Column("region", sa.String(100), nullable=True),
        sa.Column("language", sa.String(20), nullable=False, server_default="en"),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("mode", sa.String(20), nullable=False, server_default="both"),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("business_rules", JSONB(), nullable=True),
        sa.Column("operating_hours", JSONB(), nullable=True),
        sa.Column("fallback_enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("fallback_policy", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "name", name="uq_campaigns_tenant_name"),
    )
    op.create_index("ix_campaigns_tenant_id", "campaigns", ["tenant_id"], unique=False, if_not_exists=True)
    op.create_index("ix_campaigns_tenant_status", "campaigns", ["tenant_id", "status"], unique=False, if_not_exists=True)

    op.create_table(
        "campaign_agent_assignments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "agent_id",
            UUID(as_uuid=True),
            sa.ForeignKey("agents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("campaign_id", "agent_id", name="uq_campaign_agent_assignment"),
    )
    op.create_index(
        "ix_campaign_agent_assignments_tenant",
        "campaign_agent_assignments",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "campaign_knowledge_links",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("campaign_id", "document_id", name="uq_campaign_knowledge_document"),
    )
    op.create_index(
        "ix_campaign_knowledge_links_tenant",
        "campaign_knowledge_links",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "campaign_call_settings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("phone_number", sa.String(32), nullable=True),
        sa.Column("provider", sa.String(50), nullable=True),
        sa.Column("recording_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("greeting_override", sa.Text(), nullable=True),
        sa.Column("max_call_seconds", sa.Integer(), nullable=True),
        sa.Column("configuration", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "campaign_contacts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("phone_number", sa.String(32), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("crm_external_id", sa.String(255), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("last_called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "tenant_id", "campaign_id", "phone_number", name="uq_campaign_contacts_phone"
        ),
    )
    op.create_index(
        "ix_campaign_contacts_tenant_campaign",
        "campaign_contacts",
        ["tenant_id", "campaign_id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "agent_tools",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "agent_id",
            UUID(as_uuid=True),
            sa.ForeignKey("agents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=True),
        sa.Column("tool_id", sa.String(100), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("configuration", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("agent_id", "tool_id", name="uq_agent_tools_agent_tool"),
    )
    op.create_index("ix_agent_tools_tenant_agent", "agent_tools", ["tenant_id", "agent_id"], unique=False, if_not_exists=True)

    op.create_table(
        "agent_action_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column("practice_session_id", UUID(as_uuid=True), nullable=True),
        sa.Column("tool_id", sa.String(100), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("arguments", JSONB(), nullable=True),
        sa.Column("result", JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_agent_action_logs_tenant_created",
        "agent_action_logs",
        ["tenant_id", "created_at"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "agent_practice_sessions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="active"),
        sa.Column("conversation_id", sa.String(100), nullable=True),
        sa.Column("transcript", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_agent_practice_sessions_tenant",
        "agent_practice_sessions",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "agent_evaluations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "practice_session_id",
            UUID(as_uuid=True),
            sa.ForeignKey("agent_practice_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("dimensions", JSONB(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("model_provider", sa.String(50), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_agent_evaluations_tenant",
        "agent_evaluations",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )

    op.add_column(
        "calls",
        sa.Column("campaign_id", UUID(as_uuid=True), sa.ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column(
            "contact_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaign_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("calls", sa.Column("resolution_outcome", sa.String(50), nullable=True))
    op.add_column(
        "calls",
        sa.Column("is_practice", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.create_index("ix_calls_tenant_campaign", "calls", ["tenant_id", "campaign_id"], unique=False, if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_calls_tenant_campaign", table_name="calls", if_exists=True)
    op.drop_column("calls", "is_practice")
    op.drop_column("calls", "resolution_outcome")
    op.drop_column("calls", "contact_id")
    op.drop_column("calls", "campaign_id")
    op.drop_index("ix_agent_evaluations_tenant", table_name="agent_evaluations", if_exists=True)
    op.drop_table("agent_evaluations")
    op.drop_index("ix_agent_practice_sessions_tenant", table_name="agent_practice_sessions", if_exists=True)
    op.drop_table("agent_practice_sessions")
    op.drop_index("ix_agent_action_logs_tenant_created", table_name="agent_action_logs", if_exists=True)
    op.drop_table("agent_action_logs")
    op.drop_index("ix_agent_tools_tenant_agent", table_name="agent_tools", if_exists=True)
    op.drop_table("agent_tools")
    op.drop_index("ix_campaign_contacts_tenant_campaign", table_name="campaign_contacts", if_exists=True)
    op.drop_table("campaign_contacts")
    op.drop_table("campaign_call_settings")
    op.drop_index("ix_campaign_knowledge_links_tenant", table_name="campaign_knowledge_links", if_exists=True)
    op.drop_table("campaign_knowledge_links")
    op.drop_index("ix_campaign_agent_assignments_tenant", table_name="campaign_agent_assignments", if_exists=True)
    op.drop_table("campaign_agent_assignments")
    op.drop_index("ix_campaigns_tenant_status", table_name="campaigns", if_exists=True)
    op.drop_index("ix_campaigns_tenant_id", table_name="campaigns", if_exists=True)
    op.drop_table("campaigns")
    op.drop_column("agents", "operating_config")
    op.drop_column("agents", "business_rules")
    op.drop_column("agents", "conversation_style")
    op.drop_column("agents", "closing_behavior")
    op.drop_column("agents", "greeting")
    op.drop_column("agents", "personality")
    op.drop_column("agents", "language")
    op.drop_column("agents", "display_name")
