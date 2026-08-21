"""Add subscription lifecycle fields and subscription_events for billing foundation."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "009_billing_subscriptions"
down_revision = "008_call_intelligence_phase10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "subscriptions",
        "provider_subscription_id",
        existing_type=sa.String(255),
        nullable=True,
    )
    op.add_column("subscriptions", sa.Column("provider_customer_id", sa.String(255), nullable=True))
    op.add_column("subscriptions", sa.Column("billing_interval", sa.String(50), nullable=True))
    op.add_column("subscriptions", sa.Column("interval_count", sa.Integer(), nullable=True))
    op.add_column(
        "subscriptions",
        sa.Column("amount_cents", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "subscriptions",
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
    )
    op.add_column("subscriptions", sa.Column("trial_start", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscriptions", sa.Column("trial_end", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "subscriptions",
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "subscriptions",
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column("subscriptions", sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscriptions", sa.Column("grace_period_end", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscriptions", sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscriptions", sa.Column("usage_limits", JSONB(), nullable=True))
    op.add_column("subscriptions", sa.Column("metadata", JSONB(), nullable=True))

    op.alter_column("tenants", "plan", server_default="free_trial")

    op.create_table(
        "subscription_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column(
            "subscription_id",
            UUID(as_uuid=True),
            sa.ForeignKey("subscriptions.id"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_event_id", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("provider", "provider_event_id", name="uq_subscription_events_provider_event_id"),
    )
    op.create_index(
        "ix_subscription_events_tenant_id",
        "subscription_events",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_subscriptions_provider_subscription_id",
        "subscriptions",
        ["provider", "provider_subscription_id"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_subscriptions_provider_subscription_id", table_name="subscriptions", if_exists=True)
    op.drop_index("ix_subscription_events_tenant_id", table_name="subscription_events", if_exists=True)
    op.drop_table("subscription_events")
    op.alter_column("tenants", "plan", server_default="free")
    op.drop_column("subscriptions", "metadata")
    op.drop_column("subscriptions", "usage_limits")
    op.drop_column("subscriptions", "ended_at")
    op.drop_column("subscriptions", "grace_period_end")
    op.drop_column("subscriptions", "cancelled_at")
    op.drop_column("subscriptions", "cancel_at_period_end")
    op.drop_column("subscriptions", "current_period_start")
    op.drop_column("subscriptions", "trial_end")
    op.drop_column("subscriptions", "trial_start")
    op.drop_column("subscriptions", "currency")
    op.drop_column("subscriptions", "amount_cents")
    op.drop_column("subscriptions", "interval_count")
    op.drop_column("subscriptions", "billing_interval")
    op.drop_column("subscriptions", "provider_customer_id")
    op.alter_column(
        "subscriptions",
        "provider_subscription_id",
        existing_type=sa.String(255),
        nullable=False,
    )
