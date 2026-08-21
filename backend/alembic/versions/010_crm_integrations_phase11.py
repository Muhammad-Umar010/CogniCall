"""Phase 11: CRM integrations, contact links, and sync jobs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "010_crm_integrations_phase11"
down_revision = "009_billing_subscriptions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crm_integrations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="disconnected"),
        sa.Column("encrypted_access_token", sa.Text(), nullable=True),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_account_id", sa.String(255), nullable=True),
        sa.Column("configuration", JSONB(), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disconnected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "provider", name="uq_crm_integrations_tenant_provider"),
    )
    op.create_index(
        "ix_crm_integrations_tenant_id",
        "crm_integrations",
        ["tenant_id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "crm_contact_links",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "crm_integration_id",
            UUID(as_uuid=True),
            sa.ForeignKey("crm_integrations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "call_id",
            UUID(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("phone_number", sa.String(32), nullable=False),
        sa.Column("external_contact_id", sa.String(255), nullable=False),
        sa.Column("external_contact_type", sa.String(50), nullable=False, server_default="contact"),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_crm_contact_links_tenant_phone",
        "crm_contact_links",
        ["tenant_id", "phone_number"],
        unique=False,
        if_not_exists=True,
    )

    op.create_table(
        "crm_sync_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "call_id",
            UUID(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "crm_integration_id",
            UUID(as_uuid=True),
            sa.ForeignKey("crm_integrations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("provider_object_id", sa.String(255), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "tenant_id",
            "call_id",
            "crm_integration_id",
            name="uq_crm_sync_jobs_tenant_call_integration",
        ),
    )
    op.create_index(
        "ix_crm_sync_jobs_tenant_call",
        "crm_sync_jobs",
        ["tenant_id", "call_id"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_crm_sync_jobs_tenant_call", table_name="crm_sync_jobs", if_exists=True)
    op.drop_table("crm_sync_jobs")
    op.drop_index("ix_crm_contact_links_tenant_phone", table_name="crm_contact_links", if_exists=True)
    op.drop_table("crm_contact_links")
    op.drop_index("ix_crm_integrations_tenant_id", table_name="crm_integrations", if_exists=True)
    op.drop_table("crm_integrations")
