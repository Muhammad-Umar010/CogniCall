"""Add tenant-scoped indexes and integration uniqueness constraint."""

from alembic import op

revision = "004_tenant_indexes"
down_revision = "003_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"], unique=False, if_not_exists=True)
    op.create_index("ix_agents_tenant_id", "agents", ["tenant_id"], unique=False, if_not_exists=True)
    op.create_index("ix_calls_tenant_id", "calls", ["tenant_id"], unique=False, if_not_exists=True)
    op.create_index(
        "ix_calls_tenant_created_at", "calls", ["tenant_id", "created_at"], unique=False, if_not_exists=True
    )
    op.create_index(
        "ix_calls_tenant_status", "calls", ["tenant_id", "status"], unique=False, if_not_exists=True
    )
    op.create_index("ix_calls_agent_id", "calls", ["agent_id"], unique=False, if_not_exists=True)
    op.create_index(
        "ix_documents_tenant_id", "documents", ["tenant_id"], unique=False, if_not_exists=True
    )
    op.create_index(
        "ix_integrations_tenant_id", "integrations", ["tenant_id"], unique=False, if_not_exists=True
    )
    op.create_unique_constraint(
        "uq_integrations_tenant_provider", "integrations", ["tenant_id", "provider"]
    )
    op.create_index(
        "ix_subscriptions_tenant_id", "subscriptions", ["tenant_id"], unique=False, if_not_exists=True
    )
    op.create_index(
        "ix_handoff_queue_tenant_id", "handoff_queue", ["tenant_id"], unique=False, if_not_exists=True
    )
    op.create_index(
        "ix_audit_logs_tenant_id", "audit_logs", ["tenant_id"], unique=False, if_not_exists=True
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_tenant_id", table_name="audit_logs", if_exists=True)
    op.drop_index("ix_handoff_queue_tenant_id", table_name="handoff_queue", if_exists=True)
    op.drop_index("ix_subscriptions_tenant_id", table_name="subscriptions", if_exists=True)
    op.drop_constraint("uq_integrations_tenant_provider", "integrations", type_="unique")
    op.drop_index("ix_integrations_tenant_id", table_name="integrations", if_exists=True)
    op.drop_index("ix_documents_tenant_id", table_name="documents", if_exists=True)
    op.drop_index("ix_calls_agent_id", table_name="calls", if_exists=True)
    op.drop_index("ix_calls_tenant_status", table_name="calls", if_exists=True)
    op.drop_index("ix_calls_tenant_created_at", table_name="calls", if_exists=True)
    op.drop_index("ix_calls_tenant_id", table_name="calls", if_exists=True)
    op.drop_index("ix_agents_tenant_id", table_name="agents", if_exists=True)
    op.drop_index("ix_users_tenant_id", table_name="users", if_exists=True)
