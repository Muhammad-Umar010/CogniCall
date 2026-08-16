"""Phase 10: call intelligence, topics, action items, quality evaluations."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "008_call_intelligence_phase10"
down_revision = "007_call_lifecycle_phase9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "call_intelligence",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", UUID(as_uuid=True), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("processing_status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("short_summary", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(50), nullable=True),
        sa.Column("outcome_confidence", sa.Float(), nullable=True),
        sa.Column("outcome_reason", sa.Text(), nullable=True),
        sa.Column("primary_intent", sa.String(100), nullable=True),
        sa.Column("intent_confidence", sa.Float(), nullable=True),
        sa.Column("secondary_intents", JSONB(), nullable=True),
        sa.Column("overall_sentiment", sa.String(20), nullable=True),
        sa.Column("sentiment_score", sa.Float(), nullable=True),
        sa.Column("sentiment_confidence", sa.Float(), nullable=True),
        sa.Column("sentiment_reason", sa.Text(), nullable=True),
        sa.Column("agent_performance", JSONB(), nullable=True),
        sa.Column("handoff_analysis", JSONB(), nullable=True),
        sa.Column("rag_analysis", JSONB(), nullable=True),
        sa.Column("model_provider", sa.String(50), nullable=True),
        sa.Column("model_name", sa.String(100), nullable=True),
        sa.Column("prompt_version", sa.String(50), nullable=True),
        sa.Column("processing_version", sa.String(50), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_call_intelligence_tenant_id",
        "call_intelligence",
        ["tenant_id"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_call_intelligence_call_id",
        "call_intelligence",
        ["call_id"],
        unique=True,
        if_not_exists=True,
    )
    op.create_index(
        "ix_call_intelligence_processing_status",
        "call_intelligence",
        ["tenant_id", "processing_status"],
        if_not_exists=True,
    )

    op.create_table(
        "call_topics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("intelligence_id", UUID(as_uuid=True), sa.ForeignKey("call_intelligence.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("reference_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_call_topics_call_id", "call_topics", ["call_id"], if_not_exists=True)
    op.create_index("ix_call_topics_tenant_id", "call_topics", ["tenant_id"], if_not_exists=True)

    op.create_table(
        "call_action_items",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("intelligence_id", UUID(as_uuid=True), sa.ForeignKey("call_intelligence.id", ondelete="CASCADE"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(20), nullable=True),
        sa.Column("responsible_party", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_call_action_items_call_id", "call_action_items", ["call_id"], if_not_exists=True)
    op.create_index("ix_call_action_items_tenant_id", "call_action_items", ["tenant_id"], if_not_exists=True)

    op.create_table(
        "call_quality_evaluations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("call_id", UUID(as_uuid=True), sa.ForeignKey("calls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("intelligence_id", UUID(as_uuid=True), sa.ForeignKey("call_intelligence.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column("dimensions", JSONB(), nullable=True),
        sa.Column("model_provider", sa.String(50), nullable=True),
        sa.Column("model_name", sa.String(100), nullable=True),
        sa.Column("prompt_version", sa.String(50), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_call_quality_evaluations_call_id",
        "call_quality_evaluations",
        ["call_id"],
        unique=True,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_call_quality_evaluations_call_id", table_name="call_quality_evaluations", if_exists=True)
    op.drop_table("call_quality_evaluations")
    op.drop_index("ix_call_action_items_tenant_id", table_name="call_action_items", if_exists=True)
    op.drop_index("ix_call_action_items_call_id", table_name="call_action_items", if_exists=True)
    op.drop_table("call_action_items")
    op.drop_index("ix_call_topics_tenant_id", table_name="call_topics", if_exists=True)
    op.drop_index("ix_call_topics_call_id", table_name="call_topics", if_exists=True)
    op.drop_table("call_topics")
    op.drop_index("ix_call_intelligence_processing_status", table_name="call_intelligence", if_exists=True)
    op.drop_index("ix_call_intelligence_call_id", table_name="call_intelligence", if_exists=True)
    op.drop_index("ix_call_intelligence_tenant_id", table_name="call_intelligence", if_exists=True)
    op.drop_table("call_intelligence")
