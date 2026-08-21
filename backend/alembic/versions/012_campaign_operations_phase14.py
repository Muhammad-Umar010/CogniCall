"""Phase 14: production campaign operations — queue, schedule, retry, analytics."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "012_campaign_operations_phase14"
down_revision = "011_workforce_campaigns_phase13"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "campaigns",
        sa.Column("campaign_type", sa.String(20), nullable=False, server_default="blended"),
    )
    op.add_column(
        "campaigns",
        sa.Column("max_concurrent_calls", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("campaigns", sa.Column("schedule_config", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("retry_config", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("disposition_config", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("guardrail_config", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("allowed_tools", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("agent_snapshot", JSONB(), nullable=True))
    op.add_column("campaigns", sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True))
    op.add_column("campaigns", sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=True))
    op.add_column("campaigns", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("campaigns", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "campaigns",
        sa.Column("max_call_seconds", sa.Integer(), nullable=True),
    )

    op.execute(
        """
        UPDATE campaigns
        SET campaign_type = CASE
            WHEN mode = 'both' THEN 'blended'
            WHEN mode IN ('inbound', 'outbound') THEN mode
            ELSE 'blended'
        END
        """
    )
    op.execute("UPDATE campaigns SET status = 'running' WHERE status = 'active'")

    op.add_column(
        "campaign_contacts",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("campaign_contacts", sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("campaign_contacts", sa.Column("last_outcome", sa.String(50), nullable=True))
    op.add_column("campaign_contacts", sa.Column("last_disposition", sa.String(50), nullable=True))
    op.add_column(
        "campaign_contacts",
        sa.Column("last_call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index(
        "ix_campaign_contacts_queue",
        "campaign_contacts",
        ["tenant_id", "campaign_id", "status", "next_retry_at"],
        unique=False,
        if_not_exists=True,
    )

    op.add_column("calls", sa.Column("disposition", sa.String(50), nullable=True))
    op.create_index(
        "ix_calls_campaign_disposition",
        "calls",
        ["tenant_id", "campaign_id", "disposition"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_calls_campaign_status",
        "calls",
        ["tenant_id", "campaign_id", "status"],
        unique=False,
        if_not_exists=True,
    )

    op.add_column("agents", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agents", sa.Column("published_snapshot", JSONB(), nullable=True))

    op.create_table(
        "campaign_phone_numbers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phone_number", sa.String(32), nullable=False),
        sa.Column("provider", sa.String(50), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "phone_number", name="uq_campaign_phone_numbers_tenant_phone"),
    )
    op.create_index(
        "ix_campaign_phone_numbers_campaign",
        "campaign_phone_numbers",
        ["tenant_id", "campaign_id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "campaign_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("dedup_key", name="uq_campaign_events_dedup_key"),
    )
    op.create_index(
        "ix_campaign_events_campaign_created",
        "campaign_events",
        ["tenant_id", "campaign_id", "created_at"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "campaign_statistics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("total_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempted_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("answered_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("no_answer_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("successful_outcomes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_outcomes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tool_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tool_successes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("knowledge_retrievals", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("knowledge_hits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("objective_completions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dispositions", JSONB(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("campaign_id", name="uq_campaign_statistics_campaign"),
    )
    op.create_index(
        "ix_campaign_statistics_tenant",
        "campaign_statistics",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("campaign_statistics")
    op.drop_table("campaign_events")
    op.drop_table("campaign_phone_numbers")
    op.drop_column("agents", "published_snapshot")
    op.drop_column("agents", "published_at")
    op.drop_index("ix_calls_campaign_status", table_name="calls")
    op.drop_index("ix_calls_campaign_disposition", table_name="calls")
    op.drop_column("calls", "disposition")
    op.drop_index("ix_campaign_contacts_queue", table_name="campaign_contacts")
    op.drop_column("campaign_contacts", "last_call_id")
    op.drop_column("campaign_contacts", "last_disposition")
    op.drop_column("campaign_contacts", "last_outcome")
    op.drop_column("campaign_contacts", "next_retry_at")
    op.drop_column("campaign_contacts", "attempt_count")
    op.drop_column("campaigns", "max_call_seconds")
    op.drop_column("campaigns", "completed_at")
    op.drop_column("campaigns", "started_at")
    op.drop_column("campaigns", "scheduled_end")
    op.drop_column("campaigns", "scheduled_start")
    op.drop_column("campaigns", "agent_snapshot")
    op.drop_column("campaigns", "allowed_tools")
    op.drop_column("campaigns", "guardrail_config")
    op.drop_column("campaigns", "disposition_config")
    op.drop_column("campaigns", "retry_config")
    op.drop_column("campaigns", "schedule_config")
    op.drop_column("campaigns", "max_concurrent_calls")
    op.drop_column("campaigns", "campaign_type")
