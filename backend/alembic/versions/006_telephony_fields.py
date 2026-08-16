"""Add telephony fields to calls and agents."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "006_telephony_fields"
down_revision = "005_document_chunks_pgvector"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("phone_number", sa.String(20), nullable=True))
    op.create_index("ix_agents_phone_number", "agents", ["phone_number"], unique=True, if_not_exists=True)

    op.add_column("calls", sa.Column("provider", sa.String(50), nullable=True))
    op.add_column("calls", sa.Column("provider_call_id", sa.String(100), nullable=True))
    op.add_column("calls", sa.Column("from_number", sa.String(20), nullable=True))
    op.add_column("calls", sa.Column("to_number", sa.String(20), nullable=True))
    op.add_column("calls", sa.Column("failure_reason", sa.Text(), nullable=True))
    op.add_column("calls", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("calls", sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("calls", sa.Column("recording_sid", sa.String(100), nullable=True))
    op.add_column("calls", sa.Column("call_metadata", JSONB(), nullable=True))

    op.create_index("ix_calls_provider_call_id", "calls", ["provider_call_id"], unique=False, if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_calls_provider_call_id", table_name="calls", if_exists=True)
    op.drop_column("calls", "call_metadata")
    op.drop_column("calls", "recording_sid")
    op.drop_column("calls", "ended_at")
    op.drop_column("calls", "started_at")
    op.drop_column("calls", "failure_reason")
    op.drop_column("calls", "to_number")
    op.drop_column("calls", "from_number")
    op.drop_column("calls", "provider_call_id")
    op.drop_column("calls", "provider")
    op.drop_index("ix_agents_phone_number", table_name="agents")
    op.drop_column("agents", "phone_number")
