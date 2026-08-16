"""Phase 9: call lifecycle timestamps, transcript segments, call events."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "007_call_lifecycle_phase9"
down_revision = "006_telephony_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "calls",
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column("initiated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column("ringing_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column("recording_status", sa.String(50), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column("recording_duration_seconds", sa.Integer(), nullable=True),
    )
    op.add_column(
        "calls",
        sa.Column("conversation_id", sa.String(100), nullable=True),
    )

    op.create_table(
        "call_transcript_segments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("speaker", sa.String(50), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("is_final", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_call_transcript_segments_call_id",
        "call_transcript_segments",
        ["call_id"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_call_transcript_segments_tenant_call",
        "call_transcript_segments",
        ["tenant_id", "call_id"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_call_transcript_segments_call_sequence",
        "call_transcript_segments",
        ["call_id", "sequence"],
        unique=True,
        if_not_exists=True,
    )

    op.create_table(
        "call_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("dedup_key", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_call_events_tenant_call",
        "call_events",
        ["tenant_id", "call_id"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_call_events_call_created",
        "call_events",
        ["call_id", "created_at"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_call_events_dedup_key",
        "call_events",
        ["dedup_key"],
        unique=True,
        postgresql_where=sa.text("dedup_key IS NOT NULL"),
        if_not_exists=True,
    )

    op.create_index(
        "uq_calls_provider_call_id",
        "calls",
        ["provider", "provider_call_id"],
        unique=True,
        postgresql_where=sa.text("provider_call_id IS NOT NULL"),
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("uq_calls_provider_call_id", table_name="calls", if_exists=True)
    op.drop_index("ix_call_events_dedup_key", table_name="call_events", if_exists=True)
    op.drop_index("ix_call_events_call_created", table_name="call_events", if_exists=True)
    op.drop_index("ix_call_events_tenant_call", table_name="call_events", if_exists=True)
    op.drop_table("call_events")
    op.drop_index("ix_call_transcript_segments_call_sequence", table_name="call_transcript_segments", if_exists=True)
    op.drop_index("ix_call_transcript_segments_tenant_call", table_name="call_transcript_segments", if_exists=True)
    op.drop_index("ix_call_transcript_segments_call_id", table_name="call_transcript_segments", if_exists=True)
    op.drop_table("call_transcript_segments")
    op.drop_column("calls", "conversation_id")
    op.drop_column("calls", "recording_duration_seconds")
    op.drop_column("calls", "recording_status")
    op.drop_column("calls", "ringing_at")
    op.drop_column("calls", "initiated_at")
    op.drop_column("calls", "queued_at")
