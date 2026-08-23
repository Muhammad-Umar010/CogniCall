"""Phase 19: autonomous business execution workflows."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "017_phase19_auto_exec"
down_revision = "016_phase18_workforce_orch"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "autonomous_workflows",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "contact_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaign_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "campaign_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("workflow_type", sa.String(80), nullable=False, server_default="generic"),
        sa.Column("channel", sa.String(40), nullable=False, server_default="voice"),
        sa.Column("customer_request", sa.Text(), nullable=False),
        sa.Column("current_state", sa.String(30), nullable=False, server_default="created"),
        sa.Column("status", sa.String(30), nullable=False, server_default="created"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("maximum_steps", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("maximum_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("human_intervened", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("recovered", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("continue_after_call", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("plan", JSONB(), nullable=True),
        sa.Column("memory", JSONB(), nullable=True),
        sa.Column("metadata", JSONB(), nullable=True),
        sa.Column("error_information", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(80), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_autonomous_workflows_idempotency"),
    )
    op.create_index("ix_autonomous_workflows_tenant_status", "autonomous_workflows", ["tenant_id", "status"])
    op.create_index("ix_autonomous_workflows_tenant_call", "autonomous_workflows", ["tenant_id", "call_id"])
    op.create_index("ix_autonomous_workflows_next_run", "autonomous_workflows", ["status", "next_run_at"])

    op.create_table(
        "autonomous_workflow_steps",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("step_type", sa.String(40), nullable=False),
        sa.Column("action", sa.String(100), nullable=True),
        sa.Column("tool_id", sa.String(100), nullable=True),
        sa.Column("input", JSONB(), nullable=True),
        sa.Column("output", JSONB(), nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("verification_status", sa.String(40), nullable=True),
        sa.Column("verify_tool_id", sa.String(100), nullable=True),
        sa.Column("error_information", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("defer_until_call_end", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workflow_id", "sequence", name="uq_autonomous_workflow_steps_seq"),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_autonomous_workflow_steps_idempotency"),
    )
    op.create_index(
        "ix_autonomous_workflow_steps_tenant_workflow",
        "autonomous_workflow_steps",
        ["tenant_id", "workflow_id"],
    )

    op.create_table(
        "autonomous_workflow_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_id", UUID(as_uuid=True), sa.ForeignKey("autonomous_workflow_steps.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("dedup_key", name="uq_autonomous_workflow_events_dedup"),
    )
    op.create_index(
        "ix_autonomous_workflow_events_tenant_created",
        "autonomous_workflow_events",
        ["tenant_id", "created_at"],
    )

    op.create_table(
        "autonomous_workflow_actions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflows.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "step_id",
            UUID(as_uuid=True),
            sa.ForeignKey("autonomous_workflow_steps.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("tool_id", sa.String(100), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("arguments", JSONB(), nullable=True),
        sa.Column("result", JSONB(), nullable=True),
        sa.Column("error_information", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_autonomous_workflow_actions_idempotency"),
    )
    op.create_index(
        "ix_autonomous_workflow_actions_tenant_workflow",
        "autonomous_workflow_actions",
        ["tenant_id", "workflow_id"],
    )


def downgrade() -> None:
    op.drop_table("autonomous_workflow_actions")
    op.drop_table("autonomous_workflow_events")
    op.drop_table("autonomous_workflow_steps")
    op.drop_table("autonomous_workflows")
