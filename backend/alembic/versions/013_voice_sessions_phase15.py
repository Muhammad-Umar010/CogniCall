"""Phase 15: durable voice sessions and call conversation state."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "013_voice_sessions_phase15"
down_revision = "012_campaign_operations_phase14"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("calls", sa.Column("conversation_state", sa.String(40), nullable=True))
    op.add_column("calls", sa.Column("answered_by", sa.String(40), nullable=True))
    op.create_index(
        "ix_calls_tenant_conversation_state",
        "calls",
        ["tenant_id", "conversation_state"],
        unique=False,
    )

    op.create_table(
        "voice_sessions",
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
        sa.Column(
            "contact_id",
            UUID(as_uuid=True),
            sa.ForeignKey("campaign_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("conversation_id", sa.String(100), nullable=True),
        sa.Column("provider", sa.String(50), nullable=True),
        sa.Column("provider_stream_sid", sa.String(100), nullable=True),
        sa.Column("session_key", sa.String(100), nullable=True),
        sa.Column("conversation_state", sa.String(40), nullable=False, server_default="connected"),
        sa.Column("turn_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("interruption_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_state", sa.String(100), nullable=True),
        sa.Column("voice_config", JSONB(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("call_id", name="uq_voice_sessions_call"),
    )
    op.create_index(
        "ix_voice_sessions_tenant_call",
        "voice_sessions",
        ["tenant_id", "call_id"],
        unique=False,
    )
    op.create_index(
        "ix_voice_sessions_tenant_state",
        "voice_sessions",
        ["tenant_id", "conversation_state"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("voice_sessions")
    op.drop_index("ix_calls_tenant_conversation_state", table_name="calls")
    op.drop_column("calls", "answered_by")
    op.drop_column("calls", "conversation_state")
