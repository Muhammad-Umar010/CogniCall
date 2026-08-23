"""Phase 20: customer lifecycle, memory, journeys, and follow-ups."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "018_phase20_lifecycle"
down_revision = "017_phase19_auto_exec"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("phone_number", sa.String(32), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column(
            "primary_contact_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaign_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "phone_number", name="uq_customers_tenant_phone"),
    )
    op.create_index("ix_customers_tenant_id", "customers", ["tenant_id"])
    op.create_index("ix_customers_tenant_phone", "customers", ["tenant_id", "phone_number"])

    op.create_table(
        "customer_lifecycles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("state", sa.String(40), nullable=False, server_default="new"),
        sa.Column("previous_state", sa.String(40), nullable=True),
        sa.Column("source", sa.String(40), nullable=False, server_default="system"),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("extra", JSONB(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("customer_id", name="uq_customer_lifecycles_customer"),
    )
    op.create_index("ix_customer_lifecycles_tenant_state", "customer_lifecycles", ["tenant_id", "state"])

    op.create_table(
        "customer_lifecycle_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_state", sa.String(40), nullable=True),
        sa.Column("to_state", sa.String(40), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("actor", sa.String(80), nullable=True),
        sa.Column("extra", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "dedup_key", name="uq_customer_lifecycle_events_dedup"),
    )
    op.create_index(
        "ix_customer_lifecycle_events_customer",
        "customer_lifecycle_events",
        ["tenant_id", "customer_id", "created_at"],
    )

    op.create_table(
        "customer_memories",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("category", sa.String(80), nullable=False, server_default="general"),
        sa.Column("source_kind", sa.String(40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("extra", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "customer_id", "key", name="uq_customer_memories_key"),
    )
    op.create_index("ix_customer_memories_tenant_customer", "customer_memories", ["tenant_id", "customer_id"])

    op.create_table(
        "customer_preferences",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("preferred_channel", sa.String(40), nullable=True),
        sa.Column("preferred_language", sa.String(20), nullable=True),
        sa.Column("timezone", sa.String(80), nullable=True),
        sa.Column("sms_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("email_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("voice_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("opted_out", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("do_not_contact", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("quiet_hours_start", sa.String(8), nullable=True),
        sa.Column("quiet_hours_end", sa.String(8), nullable=True),
        sa.Column("frequency_limit_per_day", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("extra", JSONB(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("customer_id", name="uq_customer_preferences_customer"),
    )
    op.create_index("ix_customer_preferences_tenant", "customer_preferences", ["tenant_id"])

    op.create_table(
        "customer_journeys",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "contact_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaign_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("journey_type", sa.String(80), nullable=False),
        sa.Column("current_objective", sa.Text(), nullable=True),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_action", sa.String(120), nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="active"),
        sa.Column("plan", JSONB(), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_information", sa.Text(), nullable=True),
        sa.Column("extra", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_customer_journeys_idempotency"),
    )
    op.create_index("ix_customer_journeys_tenant_status", "customer_journeys", ["tenant_id", "status"])
    op.create_index("ix_customer_journeys_tenant_customer", "customer_journeys", ["tenant_id", "customer_id"])
    op.create_index("ix_customer_journeys_scheduled", "customer_journeys", ["status", "scheduled_at"])

    op.create_table(
        "customer_journey_steps",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "journey_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customer_journeys.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("step_type", sa.String(40), nullable=False),
        sa.Column("tool_id", sa.String(100), nullable=True),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("input", JSONB(), nullable=True),
        sa.Column("output", JSONB(), nullable=True),
        sa.Column("error_information", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("journey_id", "sequence", name="uq_customer_journey_steps_seq"),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_customer_journey_steps_idempotency"),
    )
    op.create_index("ix_customer_journey_steps_journey", "customer_journey_steps", ["tenant_id", "journey_id"])

    op.create_table(
        "customer_followups",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "journey_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customer_journeys.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("channel", sa.String(40), nullable=False, server_default="sms"),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False, server_default="scheduled"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("maximum_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("block_reason", sa.Text(), nullable=True),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_customer_followups_idempotency"),
    )
    op.create_index("ix_customer_followups_tenant_status", "customer_followups", ["tenant_id", "status"])
    op.create_index("ix_customer_followups_due", "customer_followups", ["status", "scheduled_at"])

    op.create_table(
        "customer_interactions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(40), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("outcome", sa.String(80), nullable=True),
        sa.Column("source", sa.String(40), nullable=True),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "journey_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customer_journeys.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "followup_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customer_followups.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "dedup_key", name="uq_customer_interactions_dedup"),
    )
    op.create_index(
        "ix_customer_interactions_tenant_customer",
        "customer_interactions",
        ["tenant_id", "customer_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_table("customer_interactions")
    op.drop_table("customer_followups")
    op.drop_table("customer_journey_steps")
    op.drop_table("customer_journeys")
    op.drop_table("customer_preferences")
    op.drop_table("customer_memories")
    op.drop_table("customer_lifecycle_events")
    op.drop_table("customer_lifecycles")
    op.drop_table("customers")
